"""Atomic bootloader updates for GRUB2 and systemd-boot (with #41488 + shim protection)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .detect import detect_bootloader, detect_esp_path, parse_fstab_mounts, parse_proc_mounts
from .models import BootloaderKind


def validate_grub_cfg_text(content: str, required_kernels: list[str]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    entries = [line for line in content.splitlines() if line.lstrip().startswith("menuentry ")]
    if not entries:
        errors.append("Generated grub.cfg contains zero menuentry blocks.")
    for kver in required_kernels:
        if kver and (f"vmlinuz-{kver}" not in content and kver not in content):
            errors.append(f"Generated grub.cfg is missing an entry for kernel {kver}.")
    return len(errors) == 0, errors


def update_grub2_atomic(
    required_kernels: list[str],
    *,
    grub_cfg: Path = Path("/boot/grub/grub.cfg"),
    pretend: bool = False,
) -> dict[str, Any]:
    tmp_cfg = grub_cfg.parent / "grub.cfg.tansetsu.tmp"
    bak_cfg = grub_cfg.parent / "grub.cfg.bak"

    if pretend:
        return {
            "kind": "grub2",
            "ok": True,
            "steps": [
                f"grub-mkconfig -o {tmp_cfg}",
                f"grub-script-check {tmp_cfg}",
                f"verify menuentry for {required_kernels}",
                f"backup {grub_cfg} -> {bak_cfg} and atomic replace",
            ],
            "warnings": [],
            "errors": [],
        }

    if not shutil.which("grub-mkconfig"):
        return {"kind": "grub2", "ok": False, "warnings": [], "errors": ["grub-mkconfig not found in PATH."]}

    proc = subprocess.run(["grub-mkconfig", "-o", str(tmp_cfg)], check=False, text=True, capture_output=True)
    if proc.returncode != 0 or not tmp_cfg.is_file():
        return {
            "kind": "grub2",
            "ok": False,
            "warnings": [],
            "errors": [f"grub-mkconfig failed: {proc.stderr.strip() or proc.stdout.strip()}"],
        }

    if shutil.which("grub-script-check"):
        chk = subprocess.run(["grub-script-check", str(tmp_cfg)], check=False, text=True, capture_output=True)
        if chk.returncode != 0:
            return {
                "kind": "grub2",
                "ok": False,
                "warnings": [f"Invalid temp config preserved at {tmp_cfg}"],
                "errors": [f"grub-script-check failed: {chk.stderr.strip() or chk.stdout.strip()}"],
            }

    text = tmp_cfg.read_text(encoding="utf-8", errors="replace")
    valid, errs = validate_grub_cfg_text(text, required_kernels)
    if not valid:
        return {
            "kind": "grub2",
            "ok": False,
            "warnings": [f"Rejected temp config preserved at {tmp_cfg}"],
            "errors": errs,
        }

    if grub_cfg.is_file():
        shutil.copy2(grub_cfg, bak_cfg)

    fd = os.open(str(tmp_cfg), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp_cfg, grub_cfg)

    return {
        "kind": "grub2",
        "ok": True,
        "config_path": str(grub_cfg),
        "backup_path": str(bak_cfg),
        "warnings": [],
        "errors": [],
    }


def read_efiboot_order() -> str | None:
    if not shutil.which("efibootmgr"):
        return None
    proc = subprocess.run(["efibootmgr"], check=False, text=True, capture_output=True)
    if proc.returncode != 0:
        return None
    m = re.search(r"^BootOrder:\s*([0-9A-Fa-f,]+)", proc.stdout, re.MULTILINE)
    return m.group(1) if m else None


def update_systemd_boot_safe(*, esp_path: str, shim_detected: bool, pretend: bool = False) -> dict[str, Any]:
    warnings: list[str] = []
    if shim_detected:
        warnings.append(
            "shimx64.efi detected on ESP: skipping bootctl update to preserve Secure Boot shim chain."
        )
        return {"kind": "systemd-boot", "ok": True, "skipped": True, "warnings": warnings, "errors": []}

    before_order = read_efiboot_order()
    cmd = ["bootctl", "--esp-path=" + esp_path, "--no-variables", "--graceful", "update"]
    if pretend:
        return {
            "kind": "systemd-boot",
            "ok": True,
            "command": cmd,
            "saved_boot_order": before_order,
            "warnings": warnings,
            "errors": [],
        }

    if not shutil.which("bootctl"):
        return {"kind": "systemd-boot", "ok": False, "warnings": warnings, "errors": ["bootctl not found in PATH."]}

    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    after_order = read_efiboot_order()
    if before_order and after_order and before_order != after_order:
        warnings.append(
            f"UEFI BootOrder changed ({before_order} -> {after_order}, possible systemd #41488); "
            f"restore with: efibootmgr -o {before_order}"
        )
    if proc.returncode != 0:
        return {
            "kind": "systemd-boot",
            "ok": False,
            "warnings": warnings,
            "errors": [f"bootctl update failed: {proc.stderr.strip() or proc.stdout.strip()}"],
        }
    return {
        "kind": "systemd-boot",
        "ok": True,
        "saved_boot_order": before_order,
        "warnings": warnings,
        "errors": [],
    }


def update_bootloader(required_kernels: list[str], *, pretend: bool = False) -> dict[str, Any]:
    mounts = parse_proc_mounts()
    fstab = parse_fstab_mounts()
    esp = detect_esp_path(mounts, fstab)
    info = detect_bootloader(esp)

    if info.kind == BootloaderKind.GRUB2:
        return update_grub2_atomic(
            required_kernels,
            grub_cfg=Path(info.config_path or "/boot/grub/grub.cfg"),
            pretend=pretend,
        )
    if info.kind == BootloaderKind.SYSTEMD_BOOT:
        return update_systemd_boot_safe(
            esp_path=esp,
            shim_detected=info.shim_detected,
            pretend=pretend,
        )
    return {
        "kind": info.kind.value,
        "ok": True,
        "skipped": True,
        "warnings": ["No managed GRUB2 or systemd-boot installation detected; update EFISTUB/bootloader manually."],
        "errors": [],
    }
