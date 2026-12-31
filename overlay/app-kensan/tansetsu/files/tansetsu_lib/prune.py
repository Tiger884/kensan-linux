"""Safe old kernel pruning (keep >= 2, running + verified protection, eclean-kernel[zstd])."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .bootloader import update_bootloader
from .detect import detect_esp_path, get_running_kernel, parse_fstab_mounts, parse_proc_mounts, scan_installed_kernels
from .models import KernelInfo, PrunePlan
from .state import load_state, mark_kernel_verified

MIN_KEEP = 2


def plan_prune(
    *,
    keep: int = MIN_KEEP,
    kernels: list[KernelInfo] | None = None,
    running_kernel: str | None = None,
    update_boot: bool = True,
    state_path: Path = Path("/var/lib/tansetsu/state.json"),
) -> PrunePlan:
    effective_keep = max(MIN_KEEP, keep)
    running = running_kernel or get_running_kernel()
    if kernels is None:
        state = load_state(state_path)
        mounts = parse_proc_mounts()
        fstab = parse_fstab_mounts()
        esp = detect_esp_path(mounts, fstab)
        kernels = scan_installed_kernels(state, esp_path=esp)

    protected: dict[str, str] = {}
    for k in kernels:
        if k.kver == running or k.running:
            protected[k.kver] = "running"
        elif k.pinned:
            protected[k.kver] = "pinned"

    # Guarantee at least one verified kernel is kept when pending kernels exist
    verified_kvers = [k.kver for k in kernels if k.verified]
    if verified_kvers and not any(v in protected for v in verified_kvers):
        protected[verified_kvers[0]] = "last-verified"

    # Sort newest-first heuristically by version string descending (running first)
    ordered = sorted(kernels, key=lambda k: (k.kver == running, k.verified, k.kver), reverse=True)

    to_keep: list[str] = []
    for k in ordered:
        if k.kver in protected and k.kver not in to_keep:
            to_keep.append(k.kver)
    for k in ordered:
        if len(to_keep) >= effective_keep:
            break
        if k.kver not in to_keep:
            to_keep.append(k.kver)
            protected.setdefault(k.kver, f"keep-{effective_keep}")

    to_remove = [k.kver for k in ordered if k.kver not in to_keep]
    return PrunePlan(
        keep=effective_keep,
        running_kernel=running,
        to_keep=to_keep,
        to_remove=to_remove,
        protected_reasons=protected,
        update_bootloader=update_boot,
    )


def execute_prune(
    *,
    keep: int = MIN_KEEP,
    pretend: bool = False,
    update_boot: bool = True,
) -> tuple[int, dict[str, Any], list[str], list[str]]:
    running = get_running_kernel()
    mark_kernel_verified(running, persist=not pretend)

    plan = plan_prune(keep=keep, update_boot=update_boot)
    warnings: list[str] = []
    errors: list[str] = []

    if keep < MIN_KEEP:
        warnings.append(f"Requested --keep {keep} raised to safety minimum {MIN_KEEP}.")

    if pretend or not plan.to_remove:
        return 0, {"plan": plan.to_dict(), "removed": []}, warnings, errors

    if not shutil.which("eclean-kernel"):
        errors.append("eclean-kernel is not installed (install app-admin/eclean-kernel[zstd]).")
        return 1, {"plan": plan.to_dict()}, warnings, errors

    cmd = ["eclean-kernel", "-n", str(len(plan.to_keep))]
    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    if proc.returncode != 0:
        errors.append(f"eclean-kernel failed: {proc.stderr.strip() or proc.stdout.strip()}")
        return 1, {"plan": plan.to_dict()}, warnings, errors

    boot_res = None
    if update_boot:
        boot_res = update_bootloader([running], pretend=False)
        warnings.extend(boot_res.get("warnings", []))
        if not boot_res.get("ok"):
            errors.extend(boot_res.get("errors", []))
            return 1, {"plan": plan.to_dict(), "bootloader": boot_res}, warnings, errors

    return 0, {"plan": plan.to_dict(), "removed": plan.to_remove, "bootloader": boot_res}, warnings, errors
