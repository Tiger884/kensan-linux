"""Out-of-tree kernel module (@module-rebuild) detection via Portage VDB."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .detect import VDB_ROOT

EXCLUDED_KERNEL_CATEGORIES = {"sys-kernel"}


def find_external_module_packages(vdb_root: Path = VDB_ROOT) -> list[str]:
    """Scan /var/db/pkg/*/*/CONTENTS for packages owning files under /lib/modules or /usr/lib/modules."""
    owners: set[str] = set()
    if not vdb_root.is_dir():
        return []
    for cat_dir in sorted(vdb_root.iterdir()):
        if not cat_dir.is_dir() or cat_dir.name in EXCLUDED_KERNEL_CATEGORIES:
            continue
        for pkg_dir in sorted(cat_dir.iterdir()):
            contents = pkg_dir / "CONTENTS"
            if not contents.is_file():
                continue
            try:
                for line in contents.read_text(encoding="utf-8", errors="ignore").splitlines():
                    parts = line.split()
                    if len(parts) >= 2 and parts[0] in ("obj", "sym"):
                        path = parts[1]
                        if (
                            path.startswith("/lib/modules/") or path.startswith("/usr/lib/modules/")
                        ) and (".ko" in path):
                            owners.add(f"{cat_dir.name}/{pkg_dir.name}")
                            break
            except OSError:
                continue
    return sorted(owners)


def modules_need_rebuild(
    target_kver: str,
    external_packages: list[str],
    *,
    vdb_root: Path = VDB_ROOT,
) -> list[str]:
    """Return external module packages that do not yet own any .ko files for target_kver."""
    missing: list[str] = []
    prefix1 = f"/lib/modules/{target_kver}/"
    prefix2 = f"/usr/lib/modules/{target_kver}/"
    for atom in external_packages:
        contents = vdb_root / atom / "CONTENTS"
        if not contents.is_file():
            continue
        has_target = False
        try:
            for line in contents.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0] in ("obj", "sym"):
                    if (parts[1].startswith(prefix1) or parts[1].startswith(prefix2)) and ".ko" in parts[1]:
                        has_target = True
                        break
        except OSError:
            continue
        if not has_target:
            missing.append(atom)
    return missing


def run_module_rebuild(*, pretend: bool = False) -> subprocess.CompletedProcess[str]:
    cmd = ["emerge", "--oneshot"]
    if pretend:
        cmd.append("--pretend")
    cmd.append("@module-rebuild")
    return subprocess.run(cmd, check=False, text=True, capture_output=True)
