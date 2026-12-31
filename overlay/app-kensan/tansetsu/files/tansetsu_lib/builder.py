"""Unified Zero-Brick kernel upgrade orchestrator across dist-bin, dist-src, and custom modes."""

from __future__ import annotations

import gzip
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .bootloader import update_bootloader
from .detect import (
    classify_kernel_mode,
    get_running_kernel,
    list_kernel_config_fragments,
)
from .initramfs import rebuild_initramfs
from .models import KernelMode, UpgradePlan
from .modules import find_external_module_packages, modules_need_rebuild, run_module_rebuild
from .preflight import run_preflight
from .state import mark_kernel_pending, mark_kernel_verified


def _find_latest_source_dir(src_root: Path = Path("/usr/src")) -> Path | None:
    if (src_root / "linux").exists():
        return (src_root / "linux").resolve()
    candidates = sorted(p for p in src_root.glob("linux-*") if p.is_dir())
    return candidates[-1] if candidates else None


def _seed_custom_config(target_src: Path, running_kver: str) -> str | None:
    target_cfg = target_src / ".config"
    if target_cfg.is_file():
        return str(target_cfg)

    for cand in (
        Path(f"/boot/config-{running_kver}"),
        Path(f"/usr/src/linux-{running_kver}/.config"),
    ):
        if cand.is_file():
            shutil.copy2(cand, target_cfg)
            return str(cand)

    proc_cfg = Path("/proc/config.gz")
    if proc_cfg.is_file():
        with gzip.open(proc_cfg, "rb") as gz_in:
            target_cfg.write_bytes(gz_in.read())
        return str(proc_cfg)
    return None


def apply_config_fragments(target_src: Path, fragments: list[str]) -> tuple[bool, str]:
    if not fragments:
        return True, ""
    merge_script = target_src / "scripts/kconfig/merge_config.sh"
    if merge_script.is_file():
        cmd = ["bash", str(merge_script), "-m", str(target_src / ".config"), *fragments]
        proc = subprocess.run(cmd, cwd=str(target_src), check=False, text=True, capture_output=True)
        return proc.returncode == 0, proc.stderr.strip() or proc.stdout.strip()
    # Fallback append + olddefconfig will normalize duplicates
    with (target_src / ".config").open("a", encoding="utf-8") as out:
        for frag in fragments:
            out.write(f"\n# Fragment: {frag}\n")
            out.write(Path(frag).read_text(encoding="utf-8"))
    return True, ""


def build_upgrade_plan(
    *,
    mode_override: str = "auto",
    source_dir: str | None = None,
    rebuild_modules: str = "auto",
    update_boot: bool = True,
) -> UpgradePlan:
    running = get_running_kernel()
    detected_mode, dist_atom, resolved_src = classify_kernel_mode(running)
    mode = detected_mode if mode_override == "auto" else KernelMode(mode_override)

    target_src = Path(source_dir).resolve() if source_dir else (Path(resolved_src) if resolved_src else _find_latest_source_dir())
    fragments = list_kernel_config_fragments()
    ext_pkgs = find_external_module_packages()

    steps: list[str] = ["Run pre-flight safety checks (mounts, space, cmdline, cpio)"]
    if mode == KernelMode.DIST_BIN:
        atom = "sys-kernel/gentoo-kernel-bin"
        if dist_atom and "vanilla-kernel-bin" in dist_atom:
            atom = "sys-kernel/vanilla-kernel-bin"
        steps.append(f"emerge -u1 {atom}")
    elif mode == KernelMode.DIST_SRC:
        atom = "sys-kernel/gentoo-kernel"
        if dist_atom and "vanilla-kernel" in dist_atom:
            atom = "sys-kernel/vanilla-kernel"
        if fragments:
            steps.append(f"Verify {len(fragments)} kernel config fragment(s) in /etc/kernel/config.d/")
        steps.append(f"emerge -u1 {atom}")
    else:
        steps.append(f"Prepare custom source tree {target_src or '/usr/src/linux'} and seed .config")
        if fragments:
            steps.append(f"Merge {len(fragments)} fragment(s) from /etc/kernel/config.d/ into .config")
        steps.append("make olddefconfig && make -jN && make modules_install && depmod")

    if rebuild_modules != "never" and (rebuild_modules == "always" or ext_pkgs):
        steps.append("emerge --oneshot @module-rebuild (strictly BEFORE initramfs/UKI)")

    if mode == KernelMode.CUSTOM:
        steps.append("make install (installkernel) + verify initramfs/UKI via lsinitrd")
    else:
        steps.append("Verify generated initramfs/UKI via lsinitrd")

    if update_boot:
        steps.append("Atomically update bootloader (GRUB2 / systemd-boot)")

    return UpgradePlan(
        mode=mode,
        running_kernel=running,
        target_kver=target_src.name.removeprefix("linux-") if target_src else None,
        source_dir=str(target_src) if target_src else None,
        config_fragments=fragments,
        rebuild_modules=ext_pkgs if rebuild_modules != "never" else [],
        steps=steps,
        update_bootloader=update_boot,
    )


def execute_upgrade(
    *,
    pretend: bool = False,
    mode_override: str = "auto",
    source_dir: str | None = None,
    rebuild_modules: str = "auto",
    update_boot: bool = True,
    menuconfig: bool = False,
) -> tuple[int, dict[str, Any], list[str], list[str]]:
    running = get_running_kernel()
    mark_kernel_verified(running, persist=not pretend)

    pre = run_preflight()
    plan = build_upgrade_plan(
        mode_override=mode_override,
        source_dir=source_dir,
        rebuild_modules=rebuild_modules,
        update_boot=update_boot,
    )

    warnings = list(pre.warnings())
    errors = list(pre.errors())

    if not pre.ok:
        return 10, {"plan": plan.to_dict(), "preflight": pre.to_dict()}, warnings, errors

    if pretend:
        return 0, {"plan": plan.to_dict(), "preflight": pre.to_dict()}, warnings, errors

    jobs = str(max(1, os.cpu_count() or 1))
    new_kver: str | None = None

    if plan.mode == KernelMode.DIST_BIN:
        proc = subprocess.run(["emerge", "-u1", "sys-kernel/gentoo-kernel-bin"], check=False, text=True, capture_output=True)
        if proc.returncode != 0:
            errors.append(f"emerge gentoo-kernel-bin failed: {proc.stderr.strip() or proc.stdout.strip()}")
            return 1, {"plan": plan.to_dict()}, warnings, errors
    elif plan.mode == KernelMode.DIST_SRC:
        proc = subprocess.run(["emerge", "-u1", "sys-kernel/gentoo-kernel"], check=False, text=True, capture_output=True)
        if proc.returncode != 0:
            errors.append(f"emerge gentoo-kernel failed: {proc.stderr.strip() or proc.stdout.strip()}")
            return 1, {"plan": plan.to_dict()}, warnings, errors
    else:
        src_path = Path(plan.source_dir or "/usr/src/linux")
        if not src_path.is_dir():
            errors.append(f"Kernel source directory not found: {src_path}")
            return 1, {"plan": plan.to_dict()}, warnings, errors

        seeded = _seed_custom_config(src_path, running)
        if not seeded:
            errors.append(f"Could not locate a base .config for {src_path}.")
            return 1, {"plan": plan.to_dict()}, warnings, errors

        ok_frag, frag_msg = apply_config_fragments(src_path, plan.config_fragments)
        if not ok_frag:
            errors.append(f"Failed to merge /etc/kernel/config.d fragments: {frag_msg}")
            return 1, {"plan": plan.to_dict()}, warnings, errors

        if menuconfig:
            rc = subprocess.run(["make", "menuconfig"], cwd=str(src_path), check=False).returncode
            if rc != 0:
                errors.append("make menuconfig exited with non-zero status.")
                return 1, {"plan": plan.to_dict()}, warnings, errors

        for make_cmd in (
            ["make", "olddefconfig"],
            ["make", f"-j{jobs}"],
            ["make", "modules_install"],
        ):
            proc = subprocess.run(make_cmd, cwd=str(src_path), check=False, text=True, capture_output=True)
            if proc.returncode != 0:
                errors.append(f"{' '.join(make_cmd)} failed: {proc.stderr.strip() or proc.stdout.strip()}")
                return 1, {"plan": plan.to_dict()}, warnings, errors

        rel_proc = subprocess.run(
            ["make", "-s", "kernelrelease"], cwd=str(src_path), check=False, text=True, capture_output=True
        )
        new_kver = rel_proc.stdout.strip() or plan.target_kver

        if new_kver:
            subprocess.run(["depmod", "-a", new_kver], check=False)

        # Invariant: @module-rebuild strictly BEFORE make install / initramfs
        ext_pkgs = find_external_module_packages()
        need_mod = modules_need_rebuild(new_kver or running, ext_pkgs) if rebuild_modules == "auto" else ext_pkgs
        if rebuild_modules != "never" and need_mod:
            mproc = run_module_rebuild(pretend=False)
            if mproc.returncode != 0:
                errors.append(f"@module-rebuild failed: {mproc.stderr.strip() or mproc.stdout.strip()}")
                return 1, {"plan": plan.to_dict()}, warnings, errors

        inst = subprocess.run(["make", "install"], cwd=str(src_path), check=False, text=True, capture_output=True)
        if inst.returncode != 0:
            errors.append(f"make install failed: {inst.stderr.strip() or inst.stdout.strip()}")
            return 1, {"plan": plan.to_dict()}, warnings, errors

        if new_kver:
            init_res = rebuild_initramfs(new_kver, pretend=False, verify=True)
            warnings.extend(init_res.get("warnings", []))
            if init_res.get("errors"):
                errors.extend(init_res["errors"])
                return 1, {"plan": plan.to_dict(), "initramfs": init_res}, warnings, errors

    if new_kver and new_kver != running:
        mark_kernel_pending(new_kver)

    boot_res = None
    if update_boot:
        req = [running] + ([new_kver] if new_kver and new_kver != running else [])
        boot_res = update_bootloader(req, pretend=False)
        warnings.extend(boot_res.get("warnings", []))
        if not boot_res.get("ok"):
            errors.extend(boot_res.get("errors", []))
            return 1, {"plan": plan.to_dict(), "bootloader": boot_res}, warnings, errors

    return (
        0,
        {"plan": plan.to_dict(), "installed_kver": new_kver, "bootloader": boot_res},
        warnings,
        errors,
    )
