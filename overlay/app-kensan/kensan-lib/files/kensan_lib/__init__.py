"""Shared stdlib runtime library for Kensan Linux 0.0.2 CLI utilities."""

from .cli import (
    KensanContext,
    KensanError,
    add_common_arguments,
    build_context,
    require_root,
    run_cli,
)
from .fs import (
    MANAGED_MARKER,
    check_free_space_bytes,
    format_bytes,
    is_managed_dropin,
    remove_dropin,
    write_dropin,
)
from .proc import (
    require_tool,
    run_capture,
    run_interactive,
    strip_ansi,
    which_tool,
)

VERSION = "0.0.4"

__all__ = [
    "KensanContext",
    "KensanError",
    "MANAGED_MARKER",
    "VERSION",
    "add_common_arguments",
    "build_context",
    "check_free_space_bytes",
    "format_bytes",
    "is_managed_dropin",
    "remove_dropin",
    "require_root",
    "require_tool",
    "run_capture",
    "run_cli",
    "run_interactive",
    "strip_ansi",
    "which_tool",
    "write_dropin",
]
