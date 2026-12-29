"""Filesystem and declarative drop-in helpers for Kensan Linux CLI utilities."""

from __future__ import annotations

from collections.abc import Sequence
import os
from pathlib import Path
import tempfile

from .cli import VERSION, KensanContext, KensanError, require_root

MANAGED_MARKER = "# Managed by Kensan"


def is_managed_dropin(path: Path) -> bool:
    """Return True if path exists and carries the Kensan managed header."""
    if not path.is_file():
        return False
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:512]
    except OSError:
        return False
    return MANAGED_MARKER in head


def render_dropin(tool: str, lines: Sequence[str], *, comment_prefix: str = "#") -> str:
    header = [
        f"{MANAGED_MARKER} ({tool} v{VERSION})",
        f"{comment_prefix} Drop-in configuration managed declaratively; manual edits may be overwritten.",
    ]
    body = [line.rstrip("\r\n") for line in lines]
    return "\n".join(header + body).rstrip("\n") + "\n"


def write_dropin(
    ctx: KensanContext,
    path: Path,
    lines: Sequence[str],
    *,
    mode: int = 0o644,
    force: bool = False,
) -> bool:
    """Atomically write a Kensan-managed drop-in file without clobbering unmanaged files."""
    content = render_dropin(ctx.tool, lines)

    if path.exists():
        if path.is_dir():
            raise KensanError(f"Target drop-in path '{path}' is a directory, expected a file.")
        if not force and not is_managed_dropin(path):
            existing = path.read_text(encoding="utf-8", errors="replace").strip()
            if existing:
                raise KensanError(
                    f"Refusing to overwrite unmanaged configuration file '{path}' "
                    f"(missing '{MANAGED_MARKER}' header; pass --force to replace)."
                )
        try:
            if path.read_text(encoding="utf-8", errors="replace") == content:
                ctx.debug(f"Drop-in '{path}' is already up to date.")
                return False
        except OSError:
            pass

    require_root(ctx, f"write configuration drop-in '{path}'")

    if ctx.pretend:
        ctx.info(f"Would write drop-in: {path}")
        for line in content.splitlines():
            ctx.debug(f"  | {line}")
        return True

    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(parent), text=True)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    ctx.ok(f"Wrote drop-in: {path}")
    return True


def remove_dropin(
    ctx: KensanContext,
    path: Path,
    *,
    require_managed: bool = True,
) -> bool:
    """Safely remove a Kensan-managed drop-in configuration file."""
    if not path.exists():
        ctx.debug(f"Drop-in '{path}' does not exist; nothing to remove.")
        return False
    if path.is_dir():
        raise KensanError(f"Refusing to remove directory '{path}' as a drop-in file.")
    if require_managed and not is_managed_dropin(path):
        raise KensanError(
            f"Refusing to remove unmanaged file '{path}' (missing '{MANAGED_MARKER}' header)."
        )

    require_root(ctx, f"remove configuration drop-in '{path}'")

    if ctx.pretend:
        ctx.info(f"Would remove drop-in: {path}")
        return True

    path.unlink()
    ctx.ok(f"Removed drop-in: {path}")
    return True


def check_free_space_bytes(path: Path) -> tuple[int, int]:
    """Return (available_bytes, total_bytes) on the filesystem backing path."""
    probe = path
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    st = os.statvfs(probe)
    avail = st.f_bavail * st.f_frsize
    total = st.f_blocks * st.f_frsize
    return avail, total


def format_bytes(num_bytes: int) -> str:
    """Format byte count into human-readable binary IEC units."""
    val = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(val) < 1024.0 or unit == "TiB":
            if unit == "B":
                return f"{int(val)} B"
            return f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} TiB"
