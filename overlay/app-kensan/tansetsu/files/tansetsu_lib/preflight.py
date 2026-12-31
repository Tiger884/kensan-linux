"""Pre-flight safety gate for Zero-Brick kernel upgrades."""

from __future__ import annotations

from pathlib import Path

from .detect import (
    VDB_ROOT,
    detect_bootloader,
    detect_esp_path,
    detect_initramfs_backend,
    get_running_kernel,
    inspect_mount,
    parse_fstab_mounts,
    parse_proc_mounts,
    read_vdb_use,
    scan_installed_kernels,
)
from .models import CheckFinding, PreflightReport
from .modules import find_external_module_packages, modules_need_rebuild
from .state import load_state

MIN_FREE_MIB_UKI = 250
MIN_FREE_MIB_CLASSIC = 150
MIN_FREE_INODES = 500


def _read_cmdline_sources(root: Path = Path("/")) -> tuple[str | None, str]:
    etc_cmdline = root / "etc/kernel/cmdline"
    if etc_cmdline.is_file():
        try:
            text = etc_cmdline.read_text(encoding="utf-8").strip()
            if text:
                return text, str(etc_cmdline)
        except OSError:
            pass
    dracut_dir = root / "etc/dracut.conf.d"
    if dracut_dir.is_dir():
        for conf in sorted(dracut_dir.glob("*.conf")):
            try:
                for line in conf.read_text(encoding="utf-8").splitlines():
                    s = line.strip()
                    if s.startswith("kernel_cmdline="):
                        val = s.split("=", 1)[1].strip().strip('"').strip("'")
                        if val:
                            return val, str(conf)
            except OSError:
                continue
    return None, "missing"


def run_preflight(
    *,
    target_kver: str | None = None,
    strict: bool = False,
    root: Path = Path("/"),
    vdb_root: Path = VDB_ROOT,
    proc_mounts_path: Path = Path("/proc/mounts"),
    fstab_path: Path = Path("/etc/fstab"),
    state_path: Path = Path("/var/lib/tansetsu/state.json"),
) -> PreflightReport:
    findings: list[CheckFinding] = []
    mounts_raw = parse_proc_mounts(proc_mounts_path)
    fstab_raw = parse_fstab_mounts(fstab_path)

    esp_path = detect_esp_path(mounts_raw, fstab_raw)
    boot_mount = inspect_mount("/boot", mounts_raw, fstab_raw)
    efi_mount = inspect_mount(esp_path, mounts_raw, fstab_raw)
    mounts = {"boot": boot_mount, "efi": efi_mount}

    backend = detect_initramfs_backend(vdb_root=vdb_root, root=root)
    bootloader = detect_bootloader(esp_path, boot_dir=root / "boot")
    min_free = MIN_FREE_MIB_UKI if backend.uki_enabled else MIN_FREE_MIB_CLASSIC

    # 1. Mount & rw checks
    for name, m in (("boot", boot_mount), ("efi", efi_mount)):
        if not m.mounted:
            findings.append(
                CheckFinding(
                    code=f"mount_{name}_unmounted",
                    severity="fail",
                    message=f"{m.path} is listed in fstab but not currently mounted.",
                    remediation=f"Run 'mount {m.path}' before upgrading the kernel.",
                )
            )
        elif not m.rw:
            findings.append(
                CheckFinding(
                    code=f"mount_{name}_ro",
                    severity="fail",
                    message=f"{m.path} is mounted read-only (possible dirty FAT32/FS bit).",
                    remediation=f"Run fsck on {m.path} and remount read-write before upgrading.",
                )
            )
        elif m.free_mib < min_free:
            findings.append(
                CheckFinding(
                    code=f"mount_{name}_low_space",
                    severity="fail",
                    message=f"{m.path} has only {m.free_mib} MiB free (minimum required: {min_free} MiB).",
                    remediation="Run 'tansetsu prune --pretend' to reclaim space safely.",
                )
            )
        if m.free_inodes is not None and m.free_inodes < MIN_FREE_INODES:
            findings.append(
                CheckFinding(
                    code=f"mount_{name}_low_inodes",
                    severity="fail",
                    message=f"{m.path} has only {m.free_inodes} free inodes (minimum: {MIN_FREE_INODES}).",
                    remediation="Remove unused files/old kernels from /boot.",
                )
            )

    # 2. UKI / BLS cmdline audit + Btrfs subvolume check (#961622)
    if backend.uki_enabled or backend.layout == "bls":
        cmdline, src = _read_cmdline_sources(root)
        if not cmdline:
            findings.append(
                CheckFinding(
                    code="uki_cmdline_missing",
                    severity="fail",
                    message="UKI/BLS layout active, but /etc/kernel/cmdline is missing or empty.",
                    remediation="Populate /etc/kernel/cmdline with valid root= parameters.",
                )
            )
        else:
            if "root=" not in cmdline:
                findings.append(
                    CheckFinding(
                        code="uki_cmdline_no_root",
                        severity="fail",
                        message=f"Kernel cmdline in {src} lacks a root= parameter.",
                        remediation="Add root=UUID=... (or root=PARTUUID=...) to /etc/kernel/cmdline.",
                    )
                )
            if any(tok in cmdline for tok in ("livecd", "squashfs", "cdroot")):
                findings.append(
                    CheckFinding(
                        code="uki_cmdline_livecd_leak",
                        severity="fail",
                        message=f"Kernel cmdline in {src} contains LiveCD parameters.",
                        remediation="Clean LiveCD tokens from /etc/kernel/cmdline.",
                    )
                )
            root_fs, root_opts = mounts_raw.get("/", ("unknown", set()))
            if root_fs == "btrfs":
                subvol_opts = [o for o in root_opts if o.startswith("subvol=") and o not in ("subvol=/", "subvol=")]
                if subvol_opts and "subvol=" not in cmdline:
                    findings.append(
                        CheckFinding(
                            code="btrfs_subvol_missing_in_cmdline",
                            severity="fail",
                            message=f"Root Btrfs uses {subvol_opts[0]} but cmdline lacks rootflags=subvol=... (#961622).",
                            remediation=f"Add rootflags={subvol_opts[0]} to /etc/kernel/cmdline.",
                        )
                    )

    # 3. app-alternatives/cpio[libarchive] bug (#966121)
    _, cpio_flags = read_vdb_use("app-alternatives", "cpio", vdb_root)
    if "libarchive" in cpio_flags:
        findings.append(
            CheckFinding(
                code="cpio_libarchive_bug",
                severity="fail" if strict else "warn",
                message="app-alternatives/cpio has USE=libarchive which breaks dracut/lsinitrd (#966121).",
                remediation="Rebuild app-alternatives/cpio with USE='gnu -libarchive'.",
            )
        )

    # 4. Plymouth + OpenRC 0.64.1 TTY advisory (#983182)
    if backend.plymouth.get("installed"):
        if not backend.plymouth.get("openrc_plugin"):
            findings.append(
                CheckFinding(
                    code="plymouth_missing_openrc_plugin",
                    severity="warn",
                    message="sys-boot/plymouth is installed without sys-boot/plymouth-openrc-plugin.",
                    remediation="Install sys-boot/plymouth-openrc-plugin for clean OpenRC splash handoff.",
                )
            )
        openrc_atom, _ = read_vdb_use("sys-apps", "openrc", vdb_root)
        if openrc_atom and "0.64.1" in openrc_atom:
            findings.append(
                CheckFinding(
                    code="plymouth_openrc_tty_advisory",
                    severity="info",
                    message="openrc-0.64.1 + plymouth-openrc-plugin has a known TTY switch advisory (#983182).",
                )
            )

    # 5. Duplicate grub.cfg warning
    if bootloader.duplicate_grub_cfg:
        findings.append(
            CheckFinding(
                code="grub_duplicate_cfg",
                severity="warn",
                message=f"Duplicate grub.cfg detected at {bootloader.duplicate_grub_cfg}.",
                remediation="Verify which grub.cfg UEFI boots to avoid stale boot menus.",
            )
        )

    # 6. Pending reboot & external @module-rebuild check
    state = load_state(state_path)
    running = get_running_kernel()
    kernels = scan_installed_kernels(
        state,
        boot_dir=root / "boot",
        esp_path=esp_path,
        vdb_root=vdb_root,
    )
    reboot_required = any(k.kver != running and k.kver in state.pending_kernels for k in kernels)
    check_kver = target_kver or running
    ext_pkgs = find_external_module_packages(vdb_root=vdb_root)
    rebuild_needed = modules_need_rebuild(check_kver, ext_pkgs, vdb_root=vdb_root)
    if rebuild_needed:
        findings.append(
            CheckFinding(
                code="external_modules_out_of_sync",
                severity="warn",
                message=f"External kernel modules need rebuild for {check_kver}: {', '.join(rebuild_needed)}.",
                remediation="Run 'emerge --oneshot @module-rebuild' or 'tansetsu update'.",
            )
        )

    ok = not any(f.severity == "fail" for f in findings)
    return PreflightReport(
        ok=ok,
        findings=findings,
        mounts=mounts,
        reboot_required=reboot_required,
        external_modules_rebuild_needed=rebuild_needed,
    )
