"""XDG `.desktop` discovery, custom command generation (`chmod 0755`), and KIO hygiene audits."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

from .qtkeys import KeySequenceError, canonicalize_seq

KENSAN_CASCADE_SHARE = "/usr/share/kensan-defaults/share"
SYSTEM_USR_SHARE = "/usr/share"
DEFAULT_ENVD_XDG = Path("/etc/env.d/90kensan-xdg")

_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9_-]+")


@dataclass(slots=True)
class DesktopActionMeta:
    action_id: str
    name: str
    exec_cmd: str
    shortcuts: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DesktopServiceMeta:
    desktop_id: str
    path: Path
    source_root: Path
    is_kglobalaccel_dir: bool
    name: str
    exec_cmd: str
    no_display: bool
    hidden: bool
    command_shortcut: bool
    kensan_managed: bool
    shortcuts: list[str] = field(default_factory=list)
    actions: dict[str, DesktopActionMeta] = field(default_factory=dict)
    migrate_from: tuple[str, str] | None = None

    def action_shortcuts(self, action_id: str) -> list[str]:
        if action_id == "_launch":
            return list(self.shortcuts)
        act = self.actions.get(action_id)
        return list(act.shortcuts) if act else []

    def action_exec(self, action_id: str) -> str:
        if action_id == "_launch":
            return self.exec_cmd
        act = self.actions.get(action_id)
        return act.exec_cmd if act and act.exec_cmd else self.exec_cmd


def read_envd_var(envd_path: Path, var_name: str) -> str:
    if not envd_path.is_file():
        return ""
    try:
        for raw_line in envd_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if line.startswith(f"{var_name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def resolve_xdg_data_dirs(
    explicit_xdg_data_dirs: str | Sequence[Path] | None = None,
    *,
    envd_path: Path = DEFAULT_ENVD_XDG,
) -> list[Path]:
    if explicit_xdg_data_dirs is not None:
        if isinstance(explicit_xdg_data_dirs, str):
            raw = explicit_xdg_data_dirs
        else:
            return [Path(p) for p in explicit_xdg_data_dirs]
    else:
        raw = os.environ.get("XDG_DATA_DIRS", "") or read_envd_var(envd_path, "XDG_DATA_DIRS")
        if not raw:
            raw = f"{KENSAN_CASCADE_SHARE}:/usr/local/share:{SYSTEM_USR_SHARE}"
    return [Path(p) for p in raw.split(":") if p.strip()]


def check_xdg_data_cascade(
    explicit_xdg_data_dirs: str | None = None,
    *,
    envd_path: Path = DEFAULT_ENVD_XDG,
) -> tuple[bool, list[str], str]:
    """Verify `/usr/share/kensan-defaults/share` precedes `/usr/share` in `XDG_DATA_DIRS`."""
    raw = (
        explicit_xdg_data_dirs
        if explicit_xdg_data_dirs is not None
        else (os.environ.get("XDG_DATA_DIRS", "") or read_envd_var(envd_path, "XDG_DATA_DIRS"))
    )
    parts = [p.rstrip("/") or "/" for p in raw.split(":") if p.strip()]
    if KENSAN_CASCADE_SHARE not in parts:
        return (
            False,
            parts,
            f"XDG_DATA_DIRS is missing '{KENSAN_CASCADE_SHARE}' (run 'env-update' and re-login).",
        )
    if SYSTEM_USR_SHARE in parts and parts.index(KENSAN_CASCADE_SHARE) > parts.index(SYSTEM_USR_SHARE):
        return (
            False,
            parts,
            f"'{KENSAN_CASCADE_SHARE}' must appear before '{SYSTEM_USR_SHARE}' in XDG_DATA_DIRS.",
        )
    return (
        True,
        parts,
        f"'{KENSAN_CASCADE_SHARE}' precedes '{SYSTEM_USR_SHARE}' in XDG_DATA_DIRS.",
    )


def _parse_comma_shortcuts(raw: str) -> list[str]:
    result: list[str] = []
    normalized = raw.replace("\t", "\\t")
    for part in re.split(r",|\\t|;", normalized):
        tok = part.strip()
        if not tok or tok.lower() == "none":
            continue
        try:
            canon = canonicalize_seq(tok)
        except KeySequenceError:
            canon = tok
        if canon and canon not in result:
            result.append(canon)
    return result


def parse_desktop_file(
    path: Path,
    *,
    desktop_id: str | None = None,
    source_root: Path | None = None,
    is_kglobalaccel_dir: bool = False,
) -> DesktopServiceMeta | None:
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    section = ""
    entry_data: dict[str, str] = {}
    action_tables: dict[str, dict[str, str]] = {}

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section.startswith("Desktop Action "):
                act_name = section[len("Desktop Action ") :].strip()
                if act_name:
                    action_tables.setdefault(act_name, {})
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if section == "Desktop Entry":
            entry_data.setdefault(k, v)
        elif section.startswith("Desktop Action "):
            act_name = section[len("Desktop Action ") :].strip()
            if act_name:
                action_tables.setdefault(act_name, {}).setdefault(k, v)

    if not entry_data:
        return None

    migrate_tuple: tuple[str, str] | None = None
    for tbl in (entry_data, *action_tables.values()):
        mig = tbl.get("X-KDE-Migrate-Shortcut", "")
        if "," in mig:
            old_c, old_a = mig.split(",", 1)
            migrate_tuple = (old_c.strip(), old_a.strip())
            break

    actions: dict[str, DesktopActionMeta] = {}
    for act_id, tbl in action_tables.items():
        actions[act_id] = DesktopActionMeta(
            action_id=act_id,
            name=tbl.get("Name", act_id),
            exec_cmd=tbl.get("Exec", ""),
            shortcuts=_parse_comma_shortcuts(tbl.get("X-KDE-Shortcuts", "")),
        )

    return DesktopServiceMeta(
        desktop_id=desktop_id or path.name,
        path=path,
        source_root=source_root or path.parent,
        is_kglobalaccel_dir=is_kglobalaccel_dir,
        name=entry_data.get("Name", (desktop_id or path.stem)),
        exec_cmd=entry_data.get("Exec", ""),
        no_display=entry_data.get("NoDisplay", "").lower() == "true",
        hidden=entry_data.get("Hidden", "").lower() == "true",
        command_shortcut=entry_data.get("X-KDE-GlobalAccel-CommandShortcut", "").lower() == "true",
        kensan_managed=entry_data.get("X-Kensan-Managed", "").lower() == "true",
        shortcuts=_parse_comma_shortcuts(entry_data.get("X-KDE-Shortcuts", "")),
        actions=actions,
        migrate_from=migrate_tuple,
    )


def discover_desktop_catalog(
    *,
    data_home: Path,
    data_dirs: Sequence[Path],
    include_kensan_cascade: bool = True,
) -> dict[str, DesktopServiceMeta]:
    """Scan `kglobalaccel/` and `applications/` across `$XDG_DATA_HOME` + `$XDG_DATA_DIRS` in priority order."""
    catalog: dict[str, DesktopServiceMeta] = {}
    roots = [data_home, *data_dirs]
    for root in roots:
        if not include_kensan_cascade and str(root).rstrip("/") == KENSAN_CASCADE_SHARE:
            continue
        for subdir, is_kga in (("kglobalaccel", True), ("applications", False)):
            target_dir = root / subdir
            if not target_dir.is_dir():
                continue
            for p in sorted(target_dir.glob("*.desktop")):
                if p.name in catalog:
                    # KGlobalAccel prefers kglobalaccel/<id>.desktop over applications/<id>.desktop
                    if is_kga and not catalog[p.name].is_kglobalaccel_dir:
                        meta = parse_desktop_file(
                            p, desktop_id=p.name, source_root=root, is_kglobalaccel_dir=True
                        )
                        if meta is not None:
                            catalog[p.name] = meta
                    continue
                meta = parse_desktop_file(
                    p, desktop_id=p.name, source_root=root, is_kglobalaccel_dir=is_kga
                )
                if meta is not None:
                    catalog[p.name] = meta
    return catalog


def slugify_command_id(raw: str) -> str:
    cleaned = _SLUG_CLEAN_RE.sub("-", raw.strip().lower()).strip("-_")
    if not cleaned:
        cleaned = "custom"
    if not cleaned[0].isalnum():
        cleaned = "cmd-" + cleaned
    return cleaned[:62]


def render_custom_command_desktop(*, name: str, exec_cmd: str) -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={name}\n"
        f"Exec={exec_cmd}\n"
        "StartupNotify=false\n"
        "NoDisplay=true\n"
        "X-KDE-GlobalAccel-CommandShortcut=true\n"
        "X-Kensan-Managed=true\n"
    )


def write_custom_command_desktop(
    *,
    cmd_id: str,
    name: str,
    exec_cmd: str,
    data_home: Path,
) -> Path:
    """Create `~/.local/share/applications/kensan-cmd-<slug>.desktop` with `chmod 0755`."""
    slug = slugify_command_id(cmd_id)
    apps_dir = data_home / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    dest = apps_dir / f"kensan-cmd-{slug}.desktop"
    content = render_custom_command_desktop(name=name, exec_cmd=exec_cmd)

    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", dir=str(apps_dir), text=True)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, 0o755)
        os.replace(tmp_path, dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return dest


def remove_custom_command_desktop(component_or_id: str, *, data_home: Path) -> bool:
    apps_dir = data_home / "applications"
    name = component_or_id
    if not name.endswith(".desktop"):
        if name.startswith("kensan-cmd-"):
            name = f"{name}.desktop"
        else:
            name = f"kensan-cmd-{slugify_command_id(name)}.desktop"
    target = apps_dir / name
    if not target.is_file():
        return False
    meta = parse_desktop_file(target)
    if not name.startswith("kensan-cmd-") and (meta is None or not meta.kensan_managed):
        raise ValueError(f"Refusing to delete non-Kensan desktop file '{target}'")
    target.unlink()
    return True


def refresh_ksycoca(*, runner: object | None = None) -> bool:
    """Invoke `kbuildsycoca6 --noincremental` when available to refresh Plasma 6 service cache."""
    binary = shutil.which("kbuildsycoca6")
    if not binary:
        return False
    cmd = [binary, "--noincremental"]
    if callable(runner):
        res = runner(cmd)
        return getattr(res, "returncode", 1) == 0
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return res.returncode == 0


def _uid_zero_is_unmapped_nobody() -> bool:
    """Detect rootless user-namespace sandboxes where host root:root appears as 65534:65534."""
    uid_map = Path("/proc/self/uid_map")
    if not uid_map.is_file():
        return False
    try:
        for line in uid_map.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 3:
                inside_start = int(parts[0])
                count = int(parts[2])
                if inside_start <= 0 < inside_start + count:
                    return False
        return True
    except (OSError, ValueError):
        return False


def audit_desktop_exec_perms(
    *,
    data_home: Path,
    data_dirs: Sequence[Path],
    active_service_components: set[str] | None = None,
) -> list[str]:
    """Verify `.desktop` files in `kglobalaccel/` and shortcut-bound user `applications/` are root:root or +x (KDE Issue #870)."""
    issues: list[str] = []
    allow_nobody_for_system = _uid_zero_is_unmapped_nobody()
    bound_services = active_service_components or set()

    # 1. System & user kglobalaccel/*.desktop
    for root in [data_home, *data_dirs]:
        kga_dir = root / "kglobalaccel"
        if not kga_dir.is_dir():
            continue
        is_system_root = str(root).startswith("/usr/")
        for p in sorted(kga_dir.glob("*.desktop")):
            try:
                st = p.stat()
            except OSError as exc:
                issues.append(f"{p}: broken symlink or unreadable ({exc})")
                continue
            is_root_owned = (st.st_uid == 0 and st.st_gid == 0) or (
                allow_nobody_for_system and is_system_root and st.st_uid == 65534
            )
            is_exec = bool(st.st_mode & 0o111)
            if not is_root_owned and not is_exec:
                issues.append(
                    f"{p}: owned by {st.st_uid}:{st.st_gid} with mode {oct(st.st_mode & 0o777)} "
                    "(must be root:root or chmod +x for KIO)"
                )

    # 2. User ~/.local/share/applications/*.desktop participating in global shortcuts
    #    (skip unrelated MIME association stubs like userapp-*.desktop without shortcuts)
    user_apps = data_home / "applications"
    if user_apps.is_dir():
        for p in sorted(user_apps.glob("*.desktop")):
            meta = parse_desktop_file(p)
            if meta is not None and meta.hidden:
                continue
            participates_in_shortcuts = (
                p.name.startswith("kensan-cmd-")
                or p.name in bound_services
                or (
                    meta is not None
                    and (
                        meta.command_shortcut
                        or meta.kensan_managed
                        or bool(meta.shortcuts)
                        or any(bool(a.shortcuts) for a in meta.actions.values())
                    )
                )
            )
            if not participates_in_shortcuts:
                continue
            try:
                st = p.stat()
            except OSError as exc:
                issues.append(f"{p}: broken symlink or unreadable ({exc})")
                continue
            is_root_owned = st.st_uid == 0 and st.st_gid == 0
            is_exec = bool(st.st_mode & 0o111)
            if not is_root_owned and not is_exec:
                issues.append(
                    f"{p}: user shortcut .desktop lacks executable bit ({oct(st.st_mode & 0o777)}; chmod 0755 required by KIO)"
                )

    return issues


def _extract_exec_binary(exec_cmd: str) -> str | None:
    if not exec_cmd.strip():
        return None
    try:
        tokens = shlex.split(exec_cmd)
    except ValueError:
        tokens = exec_cmd.split()
    # Skip leading 'env' or KEY=VAL assignments
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "env" or ("=" in tok and not tok.startswith("/")):
            idx += 1
            continue
        return tok
    return None


def is_exec_available(exec_cmd: str, *, extra_path: str | None = None) -> bool:
    binary = _extract_exec_binary(exec_cmd)
    if not binary:
        return False
    if "/" in binary:
        p = Path(binary)
        return p.is_file() and os.access(p, os.X_OK)
    return shutil.which(binary, path=extra_path) is not None


def audit_broken_desktop_refs(
    active_service_actions: dict[tuple[str, str], list[str]],
    *,
    catalog: dict[str, DesktopServiceMeta],
    extra_path: str | None = None,
) -> list[str]:
    """Verify every non-empty `[services][*.desktop]` binding points to an existing `.desktop` with valid `Exec=`."""
    issues: list[str] = []
    checked_pairs: set[tuple[str, str]] = set()
    for (component, action), keys in sorted(active_service_actions.items()):
        if not keys:
            continue
        if (component, action) in checked_pairs:
            continue
        checked_pairs.add((component, action))
        meta = catalog.get(component)
        if meta is None:
            issues.append(
                f"[services][{component}] ({action}={', '.join(keys)}): referenced .desktop file not found in XDG_DATA_DIRS"
            )
            continue
        if action != "_launch" and action not in meta.actions:
            issues.append(
                f"[services][{component}]: action '{action}' not defined in '{meta.path}'"
            )
            continue
        exec_cmd = meta.action_exec(action)
        if not is_exec_available(exec_cmd, extra_path=extra_path):
            issues.append(
                f"[services][{component}] ({action}): Exec={exec_cmd!r} target binary not found or not executable"
            )
    return issues
