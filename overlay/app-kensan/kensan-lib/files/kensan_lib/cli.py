"""CLI context, branded terminal output, NO_COLOR, and JSON handling."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
import sys
from typing import Any, Callable, TextIO

VERSION = "0.0.2"

_RESET = "\033[0m"
_BOLD = "\033[1m"
_CYAN_BOLD = "\033[1;36m"
_GREEN_BOLD = "\033[1;32m"
_YELLOW_BOLD = "\033[1;33m"
_RED_BOLD = "\033[1;31m"
_DIM = "\033[2m"


class KensanError(Exception):
    """Controlled CLI exception with an associated exit status."""

    def __init__(self, message: str, *, exit_code: int = 1, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code
        self.details = details or {}


def _colors_enabled(stream: TextIO, explicit_no_color: bool = False) -> bool:
    if explicit_no_color:
        return False
    # https://no-color.org/: non-empty NO_COLOR disables ANSI colors.
    if os.environ.get("NO_COLOR", "") != "":
        return False
    term = os.environ.get("TERM", "")
    if term in ("", "dumb", "unknown", "vt100"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


@dataclass(slots=True)
class KensanContext:
    """Shared execution state for a Kensan CLI invocation."""

    tool: str
    pretend: bool = False
    json_mode: bool = False
    verbose: bool = False
    no_color: bool = False

    def _prefix(self, stream: TextIO, color: str = _CYAN_BOLD) -> str:
        tag = f"[{self.tool}]"
        if _colors_enabled(stream, self.no_color):
            return f"{color}{tag}{_RESET}"
        return tag

    def _style(self, text: str, code: str, stream: TextIO) -> str:
        if _colors_enabled(stream, self.no_color):
            return f"{code}{text}{_RESET}"
        return text

    def _pretend_tag(self, stream: TextIO) -> str:
        if not self.pretend:
            return ""
        return " " + self._style("(pretend)", _YELLOW_BOLD, stream)

    def info(self, message: str) -> None:
        if self.json_mode:
            return
        p = self._prefix(sys.stdout, _CYAN_BOLD)
        print(f"{p}{self._pretend_tag(sys.stdout)} {message}", file=sys.stdout)

    def ok(self, message: str) -> None:
        if self.json_mode:
            return
        p = self._prefix(sys.stdout, _GREEN_BOLD)
        print(f"{p}{self._pretend_tag(sys.stdout)} {message}", file=sys.stdout)

    def warn(self, message: str) -> None:
        if self.json_mode:
            return
        p = self._prefix(sys.stderr, _YELLOW_BOLD)
        print(f"{p}{self._pretend_tag(sys.stderr)} WARNING: {message}", file=sys.stderr)

    def error(self, message: str) -> None:
        if self.json_mode:
            return
        p = self._prefix(sys.stderr, _RED_BOLD)
        print(f"{p} ERROR: {message}", file=sys.stderr)

    def debug(self, message: str) -> None:
        if not self.verbose or self.json_mode:
            return
        p = self._prefix(sys.stderr, _DIM)
        print(f"{p} {message}", file=sys.stderr)

    def section(self, title: str) -> None:
        if self.json_mode:
            return
        styled = self._style(f"=== {title} ===", _BOLD, sys.stdout)
        print(f"\n{self._prefix(sys.stdout)} {styled}", file=sys.stdout)

    def kv(self, key: str, value: Any, *, indent: int = 2) -> None:
        if self.json_mode:
            return
        pad = " " * indent
        k_styled = self._style(f"{key}:", _BOLD, sys.stdout)
        print(f"{pad}{k_styled} {value}", file=sys.stdout)

    def emit_json(self, payload: Any) -> None:
        print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stdout)


def add_common_arguments(
    parser: argparse.ArgumentParser,
    *,
    include_pretend: bool = True,
    default_pretend: bool = False,
    include_version: bool = True,
) -> None:
    """Attach standard Kensan UX flags to a root or subcommand parser."""
    if include_version:
        parser.add_argument(
            "--version",
            action="version",
            version=f"%(prog)s {VERSION} (Kensan Linux binsui)",
        )
    parser.add_argument(
        "--json",
        dest="json_mode",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Emit machine-readable JSON output to stdout",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        dest="verbose",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Show detailed subprocess invocations and diagnostics",
    )
    parser.add_argument(
        "--no-color",
        dest="no_color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Disable ANSI colors (also respects NO_COLOR environment variable)",
    )
    if include_pretend:
        if default_pretend:
            group = parser.add_mutually_exclusive_group()
            group.add_argument(
                "-p",
                "--pretend",
                "--dry-run",
                dest="pretend",
                action="store_true",
                default=argparse.SUPPRESS,
                help="Simulate actions without modifying the system (default)",
            )
            group.add_argument(
                "-x",
                "--execute",
                "--no-pretend",
                dest="execute",
                action="store_true",
                default=argparse.SUPPRESS,
                help="Execute changes instead of running in pretend mode",
            )
        else:
            parser.add_argument(
                "-p",
                "--pretend",
                "--dry-run",
                dest="pretend",
                action="store_true",
                default=argparse.SUPPRESS,
                help="Simulate actions without modifying the system",
            )


def build_context(
    tool: str,
    args: argparse.Namespace,
    *,
    default_pretend: bool = False,
) -> KensanContext:
    """Construct a KensanContext from parsed argparse arguments."""
    if default_pretend:
        if getattr(args, "execute", False):
            pretend = False
        else:
            pretend = getattr(args, "pretend", True)
    else:
        pretend = bool(getattr(args, "pretend", False))

    return KensanContext(
        tool=tool,
        pretend=pretend,
        json_mode=bool(getattr(args, "json_mode", False)),
        verbose=bool(getattr(args, "verbose", False)),
        no_color=bool(getattr(args, "no_color", False)),
    )


def require_root(ctx: KensanContext, action: str = "modify system state") -> None:
    """Require UID 0 for mutating actions; allow non-root inspection in pretend mode."""
    if os.geteuid() == 0:
        return
    if ctx.pretend:
        ctx.debug(f"Non-root user in pretend mode while preparing to {action}.")
        return
    raise KensanError(
        f"Root privileges are required to {action} (re-run as root or pass --pretend).",
        exit_code=1,
    )


def run_cli(tool: str, entrypoint: Callable[[list[str]], int], argv: list[str] | None = None) -> int:
    """Standard top-level wrapper handling KensanError and KeyboardInterrupt."""
    raw_args = sys.argv[1:] if argv is None else argv
    json_requested = "--json" in raw_args
    no_color_requested = "--no-color" in raw_args
    ctx = KensanContext(tool=tool, json_mode=json_requested, no_color=no_color_requested)
    try:
        return entrypoint(raw_args)
    except KensanError as exc:
        if json_requested:
            payload: dict[str, Any] = {
                "tool": tool,
                "status": "error",
                "exit_code": exc.exit_code,
                "error": exc.message,
            }
            if exc.details:
                payload["details"] = exc.details
            ctx.emit_json(payload)
        else:
            ctx.error(exc.message)
        return exc.exit_code
    except KeyboardInterrupt:
        if json_requested:
            ctx.emit_json({"tool": tool, "status": "interrupted", "exit_code": 130})
        else:
            print("", file=sys.stderr)
            ctx.warn("Interrupted by user (SIGINT).")
        return 130
