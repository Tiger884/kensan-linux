"""Kernel, mount, VDB, install.conf, and hardware config fragment detection."""

from __future__ import annotations

import os
from pathlib import Path

from .models import (
    BootloaderInfo,
    BootloaderKind,
    InitramfsBackendInfo,
    InitramfsKind,
    KernelInfo,
    KernelMode,
    MountInfo,
    StateRecord,
)

VDB_ROOT = Path("/var/db/pkg")


def get_running_kernel() -> str:
    return os.uname().release


def read_vdb_use(category: str, pkg_prefix: str, vdb_root: Path = VDB_ROOT) -> tuple[str | None, set[str]]:
    cat_dir = vdb_root / category
    if not cat_dir.is_dir():
        return None, set()
    matches = sorted(
        p for p in cat_dir.iterdir() if p.is_dir() and (p.name == pkg_prefix or p.name.startswith(pkg_prefix + "-"))
    )
    if not matches:
        return None, set()
    latest = matches[-1]
    use_file = latest / "USE"
    flags: set[str] = set()
    if use_file.is_file():
        try:
            flags = set(use_file.read_text(encoding="utf-8").split())
        except OSError:
            pass
    return f"{category}/{latest.name}", flags


def read_dist_kernel_marker(source_dir: Path) -> str | None:
    marker = source_dir / "dist-kernel"
    if marker.is_file():
        try:
            content = marker.read_text(encoding="utf-8").strip()
            return content or "dist-kernel"
        except OSError:
            return None
    return None


def classify_kernel_mode(
    kver: str,
    *,
    src_root: Path = Path("/usr/src"),
    modules_root: Path = Path("/lib/modules"),
    vdb_root: Path = VDB_ROOT,
) -> tuple[KernelMode, str | None, str | None]:
    candidates = [
        modules_root / kver / "source",
        src_root / f"linux-{kver}",
        src_root / "linux",
    ]
    resolved_src: str | None = None
    for cand in candidates:
        if cand.exists():
            try:
                real = cand.resolve()
                if resolved_src is None:
                    resolved_src = str(real)
                marker = read_dist_kernel_marker(real)
                if marker:
                    if "-kernel-bin" in marker:
                        return KernelMode.DIST_BIN, marker, str(real)
                    return KernelMode.DIST_SRC, marker, str(real)
            except OSError:
                continue

    # Fallback check against VDB if source symlink is absent
    atom_bin, _ = read_vdb_use("sys-kernel", "gentoo-kernel-bin", vdb_root)
    if atom_bin and kver.endswith("-gentoo-dist"):
        return KernelMode.DIST_BIN, atom_bin, resolved_src
    atom_src, _ = read_vdb_use("sys-kernel", "gentoo-kernel", vdb_root)
    if atom_src and kver.endswith("-gentoo-dist"):
        return KernelMode.DIST_SRC, atom_src, resolved_src

    return KernelMode.CUSTOM, None, resolved_src


def parse_proc_mounts(proc_mounts_path: Path = Path("/proc/mounts")) -> dict[str, tuple[str, set[str]]]:
    result: dict[str, tuple[str, set[str]]] = {}
    if not proc_mounts_path.is_file():
        return result
    try:
        for line in proc_mounts_path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 4:
                mp = parts[1].replace("\\040", " ")
                fstype = parts[2]
                opts = set(parts[3].split(","))
                result[mp] = (fstype, opts)
    except OSError:
        pass
    return result


def parse_fstab_mounts(fstab_path: Path = Path("/etc/fstab")) -> dict[str, str]:
    result: dict[str, str] = {}
    if not fstab_path.is_file():
        return result
    try:
        for line in fstab_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split()
            if len(parts) >= 3:
                result[parts[1]] = parts[2]
    except OSError:
        pass
    return result


def inspect_mount(
    target: str,
    mounts: dict[str, tuple[str, set[str]]],
    fstab: dict[str, str],
) -> MountInfo:
    # Find deepest mount point covering target
    p = Path(target)
    mounted_exact = target in mounts
    in_fstab = target in fstab
    cur = p
    active_mp = "/"
    while True:
        s = str(cur)
        if s in mounts:
            active_mp = s
            break
        if cur.parent == cur:
            break
        cur = cur.parent

    fstype, opts = mounts.get(active_mp, ("unknown", set()))
    is_mounted = mounted_exact or (not in_fstab and active_mp in mounts)
    is_rw = "rw" in opts and "ro" not in opts

    free_mib = 0
    total_mib = 0
    free_inodes: int | None = None
    if p.exists():
        try:
            st = os.statvfs(str(p))
            free_mib = (st.f_bavail * st.f_frsize) // (1024 * 1024)
            total_mib = (st.f_blocks * st.f_frsize) // (1024 * 1024)
            if st.f_files > 0:
                free_inodes = st.f_favail
        except OSError:
            pass

    return MountInfo(
        path=target,
        mounted=is_mounted,
        rw=is_rw,
        fstype=fstype,
        free_mib=free_mib,
        total_mib=total_mib,
        free_inodes=free_inodes,
        separate=(active_mp == target),
    )


def detect_esp_path(mounts: dict[str, tuple[str, set[str]]], fstab: dict[str, str]) -> str:
    for cand in ("/efi", "/boot/efi", "/boot"):
        if cand in mounts and mounts[cand][0] in ("vfat", "msdos", "fat32"):
            return cand
        if cand in fstab and fstab[cand] in ("vfat", "msdos", "fat32"):
            return cand
    for cand in ("/efi", "/boot/efi"):
        if Path(cand).is_dir():
            return cand
    return "/boot"


def read_install_conf(root: Path = Path("/")) -> dict[str, str]:
    conf: dict[str, str] = {}
    files: list[Path] = []
    for base in (root / "usr/lib/kernel/install.conf", root / "etc/kernel/install.conf"):
        if base.is_file():
            files.append(base)
    drop_dir = root / "etc/kernel/install.conf.d"
    if drop_dir.is_dir():
        files.extend(sorted(drop_dir.glob("*.conf")))
    for path in files:
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                k, v = stripped.split("=", 1)
                conf[k.strip()] = v.strip().strip('"').strip("'")
        except OSError:
            continue
    return conf


def list_kernel_config_fragments(config_dir: Path = Path("/etc/kernel/config.d")) -> list[str]:
    if not config_dir.is_dir():
        return []
    return [str(p) for p in sorted(config_dir.glob("*.config")) if p.is_file()]


def detect_bootloader(esp_path: str, boot_dir: Path = Path("/boot")) -> BootloaderInfo:
    esp = Path(esp_path)
    shim_detected = any(
        (esp / rel).is_file()
        for rel in ("EFI/BOOT/shimx64.efi", "EFI/gentoo/shimx64.efi", "EFI/kensan/shimx64.efi")
    )

    grub_cfg = boot_dir / "grub/grub.cfg"
    if grub_cfg.is_file() or Path("/etc/default/grub").is_file():
        entries = 0
        if grub_cfg.is_file():
            try:
                entries = sum(
                    1
                    for line in grub_cfg.read_text(encoding="utf-8", errors="replace").splitlines()
                    if line.lstrip().startswith("menuentry ")
                )
            except OSError:
                pass
        dup = None
        for cand in (esp / "EFI/BOOT/grub.cfg", esp / "EFI/gentoo/grub.cfg"):
            if cand.is_file() and cand.resolve() != grub_cfg.resolve():
                dup = str(cand)
                break
        return BootloaderInfo(
            kind=BootloaderKind.GRUB2,
            config_path=str(grub_cfg),
            esp_path=esp_path,
            shim_detected=shim_detected,
            entries_count=entries,
            duplicate_grub_cfg=dup,
        )

    loader_conf = esp / "loader/loader.conf"
    if loader_conf.is_file() or (esp / "EFI/systemd/systemd-bootx64.efi").is_file():
        entries = 0
        entries_dir = esp / "loader/entries"
        if entries_dir.is_dir():
            entries += len(list(entries_dir.glob("*.conf")))
        uki_dir = esp / "EFI/Linux"
        if uki_dir.is_dir():
            entries += len(list(uki_dir.glob("*.efi")))
        return BootloaderInfo(
            kind=BootloaderKind.SYSTEMD_BOOT,
            config_path=str(loader_conf),
            esp_path=esp_path,
            shim_detected=shim_detected,
            entries_count=entries,
        )

    return BootloaderInfo(kind=BootloaderKind.UNKNOWN, esp_path=esp_path, shim_detected=shim_detected)


def detect_initramfs_backend(
    vdb_root: Path = VDB_ROOT,
    root: Path = Path("/"),
) -> InitramfsBackendInfo:
    install_conf = read_install_conf(root)
    _, ik_flags = read_vdb_use("sys-kernel", "installkernel", vdb_root)
    plymouth_atom, _ = read_vdb_use("sys-boot", "plymouth", vdb_root)
    plymouth_openrc, _ = read_vdb_use("sys-boot", "plymouth-openrc-plugin", vdb_root)

    layout = install_conf.get("layout", "uki" if "uki" in ik_flags else ("grub" if "grub" in ik_flags else "compat"))
    uki_enabled = layout == "uki" or "uki" in ik_flags
    generator = install_conf.get("initrd_generator", "dracut" if "dracut" in ik_flags else "none")

    if uki_enabled:
        kind = InitramfsKind.INSTALLKERNEL_UKI
    elif "dracut" in ik_flags or generator == "dracut":
        kind = InitramfsKind.INSTALLKERNEL_DRACUT if ik_flags else InitramfsKind.STANDALONE_DRACUT
    else:
        kind = InitramfsKind.MONOLITHIC

    plymouth_info: dict[str, object] = {
        "installed": plymouth_atom is not None,
        "openrc_plugin": plymouth_openrc is not None,
        "theme": None,
        "in_initramfs": None,
    }
    return InitramfsBackendInfo(
        generator=generator,
        layout=layout,
        uki_enabled=uki_enabled,
        kind=kind,
        plymouth=plymouth_info,
    )


def scan_installed_kernels(
    state: StateRecord,
    *,
    boot_dir: Path = Path("/boot"),
    esp_path: str = "/efi",
    modules_root: Path = Path("/lib/modules"),
    src_root: Path = Path("/usr/src"),
    vdb_root: Path = VDB_ROOT,
) -> list[KernelInfo]:
    running = get_running_kernel()
    found: dict[str, KernelInfo] = {}

    if boot_dir.is_dir():
        for img in sorted(boot_dir.glob("vmlinuz-*")):
            kver = img.name[len("vmlinuz-") :]
            mode, dist_atom, src_dir = classify_kernel_mode(
                kver, src_root=src_root, modules_root=modules_root, vdb_root=vdb_root
            )
            initrd = None
            for cand_name in (
                f"initramfs-{kver}.img",
                f"initrd.img-{kver}",
                f"initramfs-{kver}",
            ):
                c = boot_dir / cand_name
                if c.is_file():
                    initrd = str(c)
                    break
            mod_dir = modules_root / kver
            found[kver] = KernelInfo(
                kver=kver,
                mode=mode,
                dist_atom=dist_atom,
                running=(kver == running),
                verified=(kver in state.verified_kernels or kver == running),
                pinned=(kver in state.pinned_kernels),
                image_path=str(img),
                initramfs_path=initrd,
                uki_path=None,
                modules_dir=str(mod_dir) if mod_dir.is_dir() else None,
                source_dir=src_dir,
            )

    uki_dir = Path(esp_path) / "EFI/Linux"
    if uki_dir.is_dir():
        for efi in sorted(uki_dir.glob("*.efi")):
            stem = efi.stem
            # Strip common prefix like gentoo- or kensan-
            kver = stem
            for prefix in ("kensan-", "gentoo-", "linux-"):
                if kver.startswith(prefix):
                    kver = kver[len(prefix) :]
                    break
            if kver in found:
                found[kver].uki_path = str(efi)
            else:
                mode, dist_atom, src_dir = classify_kernel_mode(
                    kver, src_root=src_root, modules_root=modules_root, vdb_root=vdb_root
                )
                mod_dir = modules_root / kver
                found[kver] = KernelInfo(
                    kver=kver,
                    mode=mode,
                    dist_atom=dist_atom,
                    running=(kver == running),
                    verified=(kver in state.verified_kernels or kver == running),
                    pinned=(kver in state.pinned_kernels),
                    image_path=None,
                    initramfs_path=None,
                    uki_path=str(efi),
                    modules_dir=str(mod_dir) if mod_dir.is_dir() else None,
                    source_dir=src_dir,
                )

    return sorted(found.values(), key=lambda k: (not k.running, k.kver))
