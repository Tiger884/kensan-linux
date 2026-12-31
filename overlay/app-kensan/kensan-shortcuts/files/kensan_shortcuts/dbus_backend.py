"""Session D-Bus backend for `org.kde.kglobalaccel` (in-process inside `kwin_wayland`).

Uses `gdbus` from `dev-libs/glib:2` with a pure-stdlib GVariant serializer and parser
(no PyQt, dbus-python, or systemd --user dependency).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any

from .qtkeys import KeySequenceError, keycode_to_seq, qkeysequence_to_seq, seq_to_qkeysequence

DBUS_DEST = "org.kde.kglobalaccel"
DBUS_MAIN_PATH = "/kglobalaccel"
DBUS_MAIN_IFACE = "org.kde.KGlobalAccel"
DBUS_COMP_IFACE = "org.kde.kglobalaccel.Component"

# KGlobalAccel::GlobalShortcutLoading::NoAutoloading (/usr/include/KF6/KGlobalAccel/kglobalaccel.h:66)
LOAD_FLAG_NO_AUTOLOADING = 4

RunnerFunc = Callable[[list[str]], subprocess.CompletedProcess[str]]


class DBusBackendError(RuntimeError):
    """Raised when a `gdbus` call fails or returns malformed GVariant output."""


@dataclass(slots=True)
class LiveShortcutInfo:
    component: str
    action: str
    friendly_component: str
    friendly_action: str
    context: str
    friendly_context: str
    keys: list[str]
    default_keys: list[str]

    @property
    def kind(self) -> str:
        return "service" if self.component.endswith(".desktop") else "runtime"


def format_gvariant_str(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def format_action_id(
    component: str,
    action: str,
    friendly_component: str = "",
    friendly_action: str = "",
) -> str:
    fc = friendly_component or component
    fa = friendly_action or action
    items = (component, action, fc, fa)
    return "[" + ", ".join(format_gvariant_str(x) for x in items) + "]"


def format_qkeysequence(seq: str) -> str:
    ints = seq_to_qkeysequence(seq)
    return "([" + ", ".join(str(x) for x in ints) + "],)"


def format_qkeysequence_list(seqs: Sequence[str]) -> str:
    cleaned = [s for s in seqs if s and s.strip() and s.strip().lower() != "none"]
    if not cleaned:
        return "@a(ai) []"
    return "[" + ", ".join(format_qkeysequence(s) for s in cleaned) + "]"


class _GVariantParser:
    """Recursive-descent parser for `gdbus call` GVariant text output."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.length = len(text)

    def _skip_ws(self) -> None:
        while self.pos < self.length and self.text[self.pos].isspace():
            self.pos += 1

    def _peek(self) -> str:
        self._skip_ws()
        if self.pos >= self.length:
            return ""
        return self.text[self.pos]

    def parse(self) -> Any:
        self._skip_ws()
        if self.pos >= self.length:
            return None
        val = self._parse_value()
        self._skip_ws()
        return val

    def _skip_type_tag(self) -> None:
        # Type annotations like `@a(ai) []`, `@ai []`, `@as []`, `@ao []`
        self.pos += 1  # consume '@'
        depth = 0
        while self.pos < self.length:
            ch = self.text[self.pos]
            if ch in "({":
                depth += 1
                self.pos += 1
            elif ch in ")}":
                if depth == 0:
                    break
                depth -= 1
                self.pos += 1
            elif ch.isspace() and depth == 0:
                break
            else:
                self.pos += 1

    def _parse_value(self) -> Any:
        self._skip_ws()
        if self.pos >= self.length:
            raise DBusBackendError("Unexpected end of GVariant input")

        ch = self.text[self.pos]
        if ch == "@":
            self._skip_type_tag()
            return self._parse_value()
        if ch == "(":
            return self._parse_tuple()
        if ch == "[":
            return self._parse_array()
        if ch == "{":
            return self._parse_dict_or_entry()
        if ch == "<":
            self.pos += 1
            inner = self._parse_value()
            self._skip_ws()
            if self.pos < self.length and self.text[self.pos] == ">":
                self.pos += 1
            return inner
        if ch in ("'", '"'):
            return self._parse_quoted_string(ch)
        if ch == "-" or ch.isdigit():
            return self._parse_number()

        # Identifier prefix: true, false, objectpath '...', uint32 4, int32 0, byte 0x00, etc.
        ident_start = self.pos
        while self.pos < self.length and (self.text[self.pos].isalnum() or self.text[self.pos] in "_."):
            self.pos += 1
        ident = self.text[ident_start : self.pos]
        if not ident:
            raise DBusBackendError(
                f"Unexpected character {self.text[self.pos]!r} at offset {self.pos} in GVariant"
            )
        if ident == "true":
            return True
        if ident == "false":
            return False
        if ident in (
            "objectpath",
            "signature",
            "uint16",
            "int16",
            "uint32",
            "int32",
            "uint64",
            "int64",
            "handle",
            "byte",
            "double",
            "just",
        ):
            return self._parse_value()
        if ident.startswith("nothing"):
            return None
        return ident

    def _parse_quoted_string(self, quote: str) -> str:
        self.pos += 1  # consume opening quote
        chars: list[str] = []
        while self.pos < self.length:
            ch = self.text[self.pos]
            self.pos += 1
            if ch == quote:
                return "".join(chars)
            if ch == "\\":
                if self.pos >= self.length:
                    break
                esc = self.text[self.pos]
                self.pos += 1
                if esc == "n":
                    chars.append("\n")
                elif esc == "t":
                    chars.append("\t")
                elif esc == "r":
                    chars.append("\r")
                elif esc in ("\\", "'", '"'):
                    chars.append(esc)
                elif esc == "x" and self.pos + 2 <= self.length:
                    hx = self.text[self.pos : self.pos + 2]
                    self.pos += 2
                    chars.append(chr(int(hx, 16)))
                elif esc == "u" and self.pos + 4 <= self.length:
                    hx = self.text[self.pos : self.pos + 4]
                    self.pos += 4
                    chars.append(chr(int(hx, 16)))
                else:
                    chars.append(esc)
            else:
                chars.append(ch)
        raise DBusBackendError("Unterminated quoted string in GVariant output")

    def _parse_number(self) -> int | float:
        start = self.pos
        if self.text[self.pos] == "-":
            self.pos += 1
        if self.text[self.pos : self.pos + 2].lower() == "0x":
            self.pos += 2
            while self.pos < self.length and self.text[self.pos] in "0123456789abcdefABCDEF":
                self.pos += 1
            return int(self.text[start : self.pos], 16)
        is_float = False
        while self.pos < self.length and (self.text[self.pos].isdigit() or self.text[self.pos] in ".eE+-"):
            if self.text[self.pos] in ".eE":
                is_float = True
            elif self.text[self.pos] in "+-" and self.text[self.pos - 1] not in "eE":
                break
            self.pos += 1
        token = self.text[start : self.pos]
        return float(token) if is_float else int(token)

    def _parse_tuple(self) -> tuple[Any, ...]:
        self.pos += 1  # '('
        items: list[Any] = []
        while True:
            ch = self._peek()
            if not ch:
                raise DBusBackendError("Unterminated tuple in GVariant output")
            if ch == ")":
                self.pos += 1
                return tuple(items)
            items.append(self._parse_value())
            ch = self._peek()
            if ch == ",":
                self.pos += 1
            elif ch == ")":
                self.pos += 1
                return tuple(items)
            else:
                raise DBusBackendError(f"Expected ',' or ')' in GVariant tuple at offset {self.pos}")

    def _parse_array(self) -> list[Any]:
        self.pos += 1  # '['
        items: list[Any] = []
        while True:
            ch = self._peek()
            if not ch:
                raise DBusBackendError("Unterminated array in GVariant output")
            if ch == "]":
                self.pos += 1
                return items
            items.append(self._parse_value())
            ch = self._peek()
            if ch == ",":
                self.pos += 1
            elif ch == "]":
                self.pos += 1
                return items
            else:
                raise DBusBackendError(f"Expected ',' or ']' in GVariant array at offset {self.pos}")

    def _parse_dict_or_entry(self) -> Any:
        self.pos += 1  # '{'
        ch = self._peek()
        if ch == "}":
            self.pos += 1
            return {}
        k = self._parse_value()
        ch = self._peek()
        if ch in (":", ","):
            self.pos += 1
        v = self._parse_value()
        result: dict[Any, Any] = {k: v}
        while self._peek() == ",":
            self.pos += 1
            if self._peek() == "}":
                break
            nk = self._parse_value()
            if self._peek() in (":", ","):
                self.pos += 1
            nv = self._parse_value()
            result[nk] = nv
        if self._peek() == "}":
            self.pos += 1
        return result


def parse_gvariant(text: str) -> Any:
    """Parse `gdbus call` stdout into native Python tuples, lists, ints, bools, and strings."""
    return _GVariantParser(text).parse()


def _decode_key_ints(raw_ints: Sequence[int]) -> list[str]:
    result: list[str] = []
    for raw in raw_ints:
        code = int(raw)
        if code <= 0:
            continue
        try:
            seq = keycode_to_seq(code)
        except KeySequenceError:
            continue
        if seq and seq not in result:
            result.append(seq)
    return result


def _decode_shortcut_info_struct(row: Sequence[Any]) -> LiveShortcutInfo:
    # Verified KGlobalShortcutInfo (ssssssaiai) field order in libKF6GlobalAccel.so.6:
    # (uniqueName, friendlyName, componentUnique, componentFriendly, contextUnique, contextFriendly, keys, defaultKeys)
    if len(row) < 8:
        raise DBusBackendError(f"Malformed KGlobalShortcutInfo tuple: {row!r}")
    return LiveShortcutInfo(
        action=str(row[0]),
        friendly_action=str(row[1]),
        component=str(row[2]),
        friendly_component=str(row[3]),
        context=str(row[4]),
        friendly_context=str(row[5]),
        keys=_decode_key_ints(row[6]),
        default_keys=_decode_key_ints(row[7]),
    )


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if not env.get("DBUS_SESSION_BUS_ADDRESS"):
        candidate = Path(f"/run/user/{os.getuid()}/bus")
        if candidate.exists():
            env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={candidate}"
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )


class DBusShortcutBackend:
    """Wrapper over `gdbus call --session` against `org.kde.kglobalaccel`."""

    def __init__(self, *, runner: RunnerFunc | None = None, gdbus_bin: str | None = None) -> None:
        self._runner = runner
        self._gdbus_bin = gdbus_bin

    def _resolve_gdbus(self) -> str | None:
        if self._gdbus_bin:
            return self._gdbus_bin
        if self._runner is not None:
            return "gdbus"
        return shutil.which("gdbus")

    def _call(self, object_path: str, method: str, *args: str) -> Any:
        gdbus = self._resolve_gdbus()
        if not gdbus:
            raise DBusBackendError("gdbus binary (dev-libs/glib:2) not found in PATH")
        cmd = [
            gdbus,
            "call",
            "--session",
            "--dest",
            DBUS_DEST,
            "--object-path",
            object_path,
            "--method",
            method,
            *args,
        ]
        runner = self._runner or _default_runner
        res = runner(cmd)
        if res.returncode != 0:
            raise DBusBackendError(
                f"gdbus {method} on {object_path} failed (rc={res.returncode}): {res.stderr.strip()}"
            )
        return parse_gvariant(res.stdout)

    def is_available(self) -> bool:
        if self._resolve_gdbus() is None:
            return False
        if self._runner is None and not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            if not Path(f"/run/user/{os.getuid()}/bus").exists():
                return False
        try:
            out = self._call(DBUS_MAIN_PATH, f"{DBUS_MAIN_IFACE}.allComponents")
            return isinstance(out, tuple) and len(out) >= 1 and isinstance(out[0], list)
        except Exception:
            return False

    def all_components(self) -> list[str]:
        out = self._call(DBUS_MAIN_PATH, f"{DBUS_MAIN_IFACE}.allComponents")
        if not isinstance(out, tuple) or not out or not isinstance(out[0], list):
            return []
        return [str(p) for p in out[0]]

    def component_shortcuts(self, object_path: str) -> list[LiveShortcutInfo]:
        out = self._call(object_path, f"{DBUS_COMP_IFACE}.allShortcutInfos")
        if not isinstance(out, tuple) or not out or not isinstance(out[0], list):
            return []
        return [_decode_shortcut_info_struct(row) for row in out[0]]

    def list_all_shortcuts(self) -> dict[tuple[str, str], LiveShortcutInfo]:
        registry: dict[tuple[str, str], LiveShortcutInfo] = {}
        for comp_path in self.all_components():
            for info in self.component_shortcuts(comp_path):
                # Prefer 'default' context if a component uses multiple contexts
                pair = (info.component, info.action)
                if pair not in registry or info.context == "default":
                    registry[pair] = info
        return registry

    def action_list(self, seq: str) -> list[str]:
        out = self._call(
            DBUS_MAIN_PATH,
            f"{DBUS_MAIN_IFACE}.actionList",
            format_qkeysequence(seq),
        )
        if not isinstance(out, tuple) or not out or not isinstance(out[0], list):
            return []
        return [str(x) for x in out[0]]

    def global_shortcuts_by_key(self, seq: str, *, match_type: int = 0) -> list[LiveShortcutInfo]:
        out = self._call(
            DBUS_MAIN_PATH,
            f"{DBUS_MAIN_IFACE}.globalShortcutsByKey",
            format_qkeysequence(seq),
            f"({int(match_type)},)",
        )
        if not isinstance(out, tuple) or not out or not isinstance(out[0], list):
            return []
        return [_decode_shortcut_info_struct(row) for row in out[0]]

    def get_shortcut_keys(
        self,
        component: str,
        action: str,
        friendly_component: str = "",
        friendly_action: str = "",
    ) -> list[str]:
        aid = format_action_id(component, action, friendly_component, friendly_action)
        out = self._call(DBUS_MAIN_PATH, f"{DBUS_MAIN_IFACE}.shortcutKeys", aid)
        if not isinstance(out, tuple) or not out or not isinstance(out[0], list):
            return []
        decoded: list[str] = []
        for elem in out[0]:
            # Each element of a(ai) is a 1-tuple ([k0, k1, k2, k3],)
            arr = elem[0] if isinstance(elem, tuple) and elem else elem
            if isinstance(arr, list):
                seq = qkeysequence_to_seq(arr)
                if seq and seq not in decoded:
                    decoded.append(seq)
        return decoded

    def set_foreign_shortcut_keys(
        self,
        component: str,
        action: str,
        keys: Sequence[str],
        *,
        friendly_component: str = "",
        friendly_action: str = "",
    ) -> None:
        aid = format_action_id(component, action, friendly_component, friendly_action)
        klist = format_qkeysequence_list(keys)
        self._call(DBUS_MAIN_PATH, f"{DBUS_MAIN_IFACE}.setForeignShortcutKeys", aid, klist)

    def register_and_set_shortcut_keys(
        self,
        component: str,
        action: str,
        keys: Sequence[str],
        *,
        friendly_component: str = "",
        friendly_action: str = "",
        flags: int = LOAD_FLAG_NO_AUTOLOADING,
    ) -> list[str]:
        aid = format_action_id(component, action, friendly_component, friendly_action)
        klist = format_qkeysequence_list(keys)
        self._call(DBUS_MAIN_PATH, f"{DBUS_MAIN_IFACE}.doRegister", aid)
        out = self._call(
            DBUS_MAIN_PATH,
            f"{DBUS_MAIN_IFACE}.setShortcutKeys",
            aid,
            klist,
            f"uint32 {int(flags)}",
        )
        if not isinstance(out, tuple) or not out or not isinstance(out[0], list):
            return []
        decoded: list[str] = []
        for elem in out[0]:
            arr = elem[0] if isinstance(elem, tuple) and elem else elem
            if isinstance(arr, list):
                seq = qkeysequence_to_seq(arr)
                if seq and seq not in decoded:
                    decoded.append(seq)
        return decoded

    def apply_and_verify(
        self,
        *,
        component: str,
        action: str,
        keys: Sequence[str],
        already_registered: bool,
        friendly_component: str = "",
        friendly_action: str = "",
        is_new_desktop_command: bool = False,
    ) -> tuple[bool, str | None]:
        """Apply a binding over D-Bus and verify activation via `shortcutKeys`.

        Returns `(relogin_recommended, warning_message)`.
        """
        expected = [k for k in keys if k]
        if already_registered:
            self.set_foreign_shortcut_keys(
                component,
                action,
                expected,
                friendly_component=friendly_component,
                friendly_action=friendly_action,
            )
        else:
            self.register_and_set_shortcut_keys(
                component,
                action,
                expected,
                friendly_component=friendly_component,
                friendly_action=friendly_action,
                flags=LOAD_FLAG_NO_AUTOLOADING,
            )

        observed = self.get_shortcut_keys(component, action, friendly_component, friendly_action)

        relogin = False
        warn: str | None = None
        if component == "kwin" and action.startswith("Walk Through Windows"):
            relogin = True
            warn = (
                f"{component}/{action}: KWin Task Switcher D-Bus updates may require re-login to take effect."
            )
        elif set(observed) != set(expected):
            relogin = True
            warn = (
                f"{component}/{action}: D-Bus shortcutKeys returned {observed} (expected {expected}); "
                "Plasma Wayland re-login recommended."
            )
        elif is_new_desktop_command:
            # Verify component object path exists in allComponents
            comp_paths = self.all_components()
            sanitized = component.replace(".", "_2e").replace("-", "_2d")
            if not any(
                p.endswith(f"/{component}") or p.endswith(f"/{sanitized}") for p in comp_paths
            ):
                relogin = True
                warn = (
                    f"{component}: newly created .desktop command was not yet activated in KSycoca/kglobalacceld; "
                    "re-login recommended."
                )

        return relogin, warn
