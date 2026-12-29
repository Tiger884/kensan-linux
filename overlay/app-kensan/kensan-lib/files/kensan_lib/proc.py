"""Safe subprocess helpers without shell=True, preserving TTY and signals."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import os
import re
import shlex
import shutil
import signal
import subprocess

from .cli import KensanContext, KensanError

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


def strip_ansi(text: str) -> str:
    """Remove ANSI CSI escape sequences from captured tool output."""
    return _ANSI_RE.sub("", text)


def which_tool(binary: str) -> str | None:
    """Locate an executable on PATH without invoking a shell."""
    return shutil.which(binary)


def require_tool(binary: str, package_hint: str = "") -> str:
    """Return full path to executable or raise KensanError with package hint."""
    resolved = shutil.which(binary)
    if resolved is not None:
        return resolved
    hint = f" (install {package_hint})" if package_hint else ""
    raise KensanError(f"Required upstream tool '{binary}' was not found in PATH{hint}.")


def _merged_env(ctx: KensanContext, extra_env: Mapping[str, str] | None) -> dict[str, str]:
    env = dict(os.environ)
    if ctx.no_color and "NO_COLOR" not in env:
        env["NO_COLOR"] = "1"
    if extra_env:
        env.update(extra_env)
    return env


def format_cmd(argv: Sequence[str]) -> str:
    return shlex.join(str(x) for x in argv)


def run_interactive(
    ctx: KensanContext,
    argv: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    respect_pretend: bool = False,
) -> int:
    """Execute command inheriting TTY stdin/stdout/stderr and forwarding signals."""
    cmd_list = [str(x) for x in argv]
    cmd_display = format_cmd(cmd_list)

    if respect_pretend and ctx.pretend:
        if ctx.json_mode:
            return 0
        ctx.info(f"Would run: {cmd_display}")
        return 0

    ctx.debug(f"Exec (TTY): {cmd_display}")

    proc: subprocess.Popen[bytes] | None = None
    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)

    def _forward_signal(signum: int, _frame: object) -> None:
        if proc is not None and proc.poll() is None:
            try:
                proc.send_signal(signum)
            except ProcessLookupError:
                pass

    try:
        signal.signal(signal.SIGINT, _forward_signal)
        signal.signal(signal.SIGTERM, _forward_signal)
        proc = subprocess.Popen(cmd_list, env=_merged_env(ctx, env))
        rc = proc.wait()
    except FileNotFoundError as exc:
        raise KensanError(f"Executable not found: {cmd_list[0]}") from exc
    finally:
        signal.signal(signal.SIGINT, prev_sigint)
        signal.signal(signal.SIGTERM, prev_sigterm)

    if rc < 0:
        return 128 + (-rc)
    return rc


def run_capture(
    ctx: KensanContext,
    argv: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    timeout: int | None = None,
    strip_codes: bool = False,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute command capturing stdout/stderr without shell=True."""
    cmd_list = [str(x) for x in argv]
    ctx.debug(f"Exec (capture): {format_cmd(cmd_list)}")
    try:
        res = subprocess.run(
            cmd_list,
            input=input_text,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            env=_merged_env(ctx, env),
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise KensanError(f"Executable not found: {cmd_list[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise KensanError(f"Command timed out after {timeout}s: {format_cmd(cmd_list)}") from exc

    if strip_codes:
        return subprocess.CompletedProcess(
            args=res.args,
            returncode=res.returncode,
            stdout=strip_ansi(res.stdout),
            stderr=strip_ansi(res.stderr),
        )
    return res
