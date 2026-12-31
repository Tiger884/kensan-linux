"""Initramfs/UKI generation and lsinitrd + .config cross-verification."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .detect import detect_initramfs_backend
from .models import InitramfsKind

# Map filesystem/storage requirement -> (Kconfig symbol, expected module basename in lsinitrd)
ROOT_REQUIREMENT_MAP: dict[str, tuple[str, str]] = {
    "ext4": ("CONFIG_EXT4_FS", "ext4"),
    "btrfs": ("CONFIG_BTRFS_FS", "btrfs"),
    "xfs": ("CONFIG_XFS_FS", "xfs"),
    "nvme": ("CONFIG_BLK_DEV_NVME", "nvme"),
    "dm-crypt": ("CONFIG_DM_CRYPT", "dm-crypt"),
    "ahci": ("CONFIG_SATA_AHCI", "ahci"),
}


def parse_kernel_config(config_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not config_path.is_file():
        return values
    try:
        for line in config_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            values[k.strip()] = v.strip()
    except OSError:
        pass
    return values


def verify_initramfs(
    image_path: Path,
    *,
    required_drivers: list[str] | None = None,
    kernel_config_path: Path | None = None,
    lsinitrd_output: str | None = None,
) -> tuple[bool, list[str], list[str]]:
    """
    Cross-verify an initramfs or UKI .efi image using lsinitrd and kernel .config.
    Returns (ok, warnings, errors).
    """
    warnings: list[str] = []
    errors: list[str] = []

    if lsinitrd_output is None:
        if not image_path.is_file():
            return False, warnings, [f"Initramfs/UKI image not found: {image_path}"]
        if not shutil.which("lsinitrd"):
            warnings.append("lsinitrd not available; skipping initramfs content verification.")
            return True, warnings, errors
        proc = subprocess.run(["lsinitrd", str(image_path)], check=False, text=True, capture_output=True)
        if proc.returncode != 0:
            return False, warnings, [f"lsinitrd failed on {image_path}: {proc.stderr.strip() or proc.stdout.strip()}"]
        listing = proc.stdout
    else:
        listing = lsinitrd_output

    kconfig = parse_kernel_config(kernel_config_path) if kernel_config_path else {}
    reqs = required_drivers or []

    for req in reqs:
        kconfig_sym, mod_name = ROOT_REQUIREMENT_MAP.get(req, (f"CONFIG_{req.upper()}", req))
        cfg_val = kconfig.get(kconfig_sym)
        if cfg_val == "y":
            # Built-in monolithically in kernel image — does not need to be in initramfs
            continue
        if cfg_val == "m" or cfg_val is None:
            if f"{mod_name}.ko" not in listing and f"/{mod_name}.ko" not in listing:
                errors.append(
                    f"Required driver '{req}' ({kconfig_sym}={cfg_val or 'unknown'}) is missing from {image_path}."
                )

    return len(errors) == 0, warnings, errors


def rebuild_initramfs(
    kver: str,
    *,
    pretend: bool = False,
    verify: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    backend = detect_initramfs_backend()
    if backend.kind == InitramfsKind.MONOLITHIC and not force:
        return {
            "kver": kver,
            "skipped": True,
            "reason": "Monolithic kernel configuration (no initramfs generator enabled).",
            "verified": True,
            "warnings": [],
            "errors": [],
        }

    out_path = Path(f"/boot/initramfs-{kver}.img")
    cmd = ["dracut", "--kver", kver, "--force" if force else "--no-hostonly-cmdline", str(out_path)]
    if backend.kind in (InitramfsKind.INSTALLKERNEL_UKI, InitramfsKind.INSTALLKERNEL_DRACUT):
        if shutil.which("installkernel"):
            vmlinuz = Path(f"/boot/vmlinuz-{kver}")
            if vmlinuz.is_file():
                cmd = ["installkernel", kver, str(vmlinuz)]

    if pretend:
        return {
            "kver": kver,
            "skipped": False,
            "command": cmd,
            "verified": None,
            "warnings": [],
            "errors": [],
        }

    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    if proc.returncode != 0:
        return {
            "kver": kver,
            "skipped": False,
            "command": cmd,
            "verified": False,
            "warnings": [],
            "errors": [f"Command {' '.join(cmd)} failed: {proc.stderr.strip() or proc.stdout.strip()}"],
        }

    warnings: list[str] = []
    errors: list[str] = []
    verified = True
    if verify and out_path.is_file():
        cfg = Path(f"/boot/config-{kver}")
        if not cfg.is_file():
            cfg = Path(f"/usr/src/linux-{kver}/.config")
        verified, warnings, errors = verify_initramfs(out_path, kernel_config_path=cfg if cfg.is_file() else None)

    return {
        "kver": kver,
        "skipped": False,
        "command": cmd,
        "verified": verified,
        "warnings": warnings,
        "errors": errors,
    }
