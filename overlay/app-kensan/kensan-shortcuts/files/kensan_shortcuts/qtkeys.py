"""Bidirectional QKeySequence <-> Qt 6 keycode converter and Cyrillic layout safety validator.

Constants verified against /usr/include/qt6/QtCore/qnamespace.h and Qt 6 QKeySequence::PortableText.
"""

from __future__ import annotations

from collections.abc import Sequence

# Qt::KeyboardModifier bitmasks (/usr/include/qt6/QtCore/qnamespace.h:1072-1082)
NO_MODIFIER = 0x00000000
SHIFT_MODIFIER = 0x02000000
CONTROL_MODIFIER = 0x04000000
ALT_MODIFIER = 0x08000000
META_MODIFIER = 0x10000000
KEYPAD_MODIFIER = 0x20000000
GROUP_SWITCH_MODIFIER = 0x40000000
MODIFIER_MASK = 0xFE000000
KEY_MASK = 0x01FFFFFF

# Canonical modifier order: Meta+Ctrl+Alt+Shift(+Num)+<Key>
_MODIFIER_ORDER: tuple[tuple[int, str], ...] = (
    (META_MODIFIER, "Meta"),
    (CONTROL_MODIFIER, "Ctrl"),
    (ALT_MODIFIER, "Alt"),
    (SHIFT_MODIFIER, "Shift"),
    (KEYPAD_MODIFIER, "Num"),
)

_MODIFIER_ALIASES: dict[str, int] = {
    "meta": META_MODIFIER,
    "super": META_MODIFIER,
    "win": META_MODIFIER,
    "super_l": META_MODIFIER,
    "super_r": META_MODIFIER,
    "ctrl": CONTROL_MODIFIER,
    "control": CONTROL_MODIFIER,
    "alt": ALT_MODIFIER,
    "shift": SHIFT_MODIFIER,
    "num": KEYPAD_MODIFIER,
    "keypad": KEYPAD_MODIFIER,
}

# Canonical Qt 6 PortableText key names (/usr/include/qt6/QtCore/qnamespace.h:529-1070)
KEY_SPACE = 0x00000020
KEY_ESCAPE = 0x01000000
KEY_TAB = 0x01000001
KEY_BACKTAB = 0x01000002
KEY_BACKSPACE = 0x01000003
KEY_RETURN = 0x01000004
KEY_ENTER = 0x01000005
KEY_INSERT = 0x01000006
KEY_DELETE = 0x01000007
KEY_PAUSE = 0x01000008
KEY_PRINT = 0x01000009
KEY_SYSREQ = 0x0100000A
KEY_CLEAR = 0x0100000B
KEY_HOME = 0x01000010
KEY_END = 0x01000011
KEY_LEFT = 0x01000012
KEY_UP = 0x01000013
KEY_RIGHT = 0x01000014
KEY_DOWN = 0x01000015
KEY_PAGE_UP = 0x01000016
KEY_PAGE_DOWN = 0x01000017
KEY_SHIFT = 0x01000020
KEY_CONTROL = 0x01000021
KEY_META = 0x01000022
KEY_ALT = 0x01000023
KEY_CAPSLOCK = 0x01000024
KEY_NUMLOCK = 0x01000025
KEY_SCROLLLOCK = 0x01000026

KEY_VOLUME_DOWN = 0x01000070
KEY_VOLUME_MUTE = 0x01000071
KEY_VOLUME_UP = 0x01000072
KEY_SEARCH = 0x01000092
KEY_MON_BRIGHTNESS_UP = 0x010000B2
KEY_MON_BRIGHTNESS_DOWN = 0x010000B3
KEY_KEYBOARD_LIGHT_ON_OFF = 0x010000B4
KEY_KEYBOARD_BRIGHTNESS_UP = 0x010000B5
KEY_KEYBOARD_BRIGHTNESS_DOWN = 0x010000B6
KEY_SCREENSAVER = 0x010000BA
KEY_CALCULATOR = 0x010000CB
KEY_DISPLAY = 0x010000D1
KEY_MIC_MUTE = 0x01000113

_CODE_TO_NAME: dict[int, str] = {
    KEY_SPACE: "Space",
    KEY_ESCAPE: "Esc",
    KEY_TAB: "Tab",
    KEY_BACKTAB: "Backtab",
    KEY_BACKSPACE: "Backspace",
    KEY_RETURN: "Return",
    KEY_ENTER: "Enter",
    KEY_INSERT: "Ins",
    KEY_DELETE: "Del",
    KEY_PAUSE: "Pause",
    KEY_PRINT: "Print",
    KEY_SYSREQ: "SysReq",
    KEY_CLEAR: "Clear",
    KEY_HOME: "Home",
    KEY_END: "End",
    KEY_LEFT: "Left",
    KEY_UP: "Up",
    KEY_RIGHT: "Right",
    KEY_DOWN: "Down",
    KEY_PAGE_UP: "PgUp",
    KEY_PAGE_DOWN: "PgDown",
    KEY_SHIFT: "Shift",
    KEY_CONTROL: "Ctrl",
    KEY_META: "Meta",
    KEY_ALT: "Alt",
    KEY_CAPSLOCK: "CapsLock",
    KEY_NUMLOCK: "NumLock",
    KEY_SCROLLLOCK: "ScrollLock",
    0x01000053: "Super_L",
    0x01000054: "Super_R",
    0x01000055: "Menu",
    0x01000056: "Hyper_L",
    0x01000057: "Hyper_R",
    0x01000058: "Help",
    0x01000061: "Back",
    0x01000062: "Forward",
    0x01000063: "Stop",
    0x01000064: "Refresh",
    KEY_VOLUME_DOWN: "Volume Down",
    KEY_VOLUME_MUTE: "Volume Mute",
    KEY_VOLUME_UP: "Volume Up",
    0x01000073: "Bass Boost",
    0x01000074: "Bass Up",
    0x01000075: "Bass Down",
    0x01000076: "Treble Up",
    0x01000077: "Treble Down",
    0x01000080: "Media Play",
    0x01000081: "Media Stop",
    0x01000082: "Media Previous",
    0x01000083: "Media Next",
    0x01000084: "Media Record",
    0x01000085: "Media Pause",
    0x01000086: "Toggle Media Play/Pause",
    0x01000090: "Home Page",
    0x01000091: "Favorites",
    KEY_SEARCH: "Search",
    0x01000093: "Standby",
    0x01000094: "Open URL",
    0x010000A0: "Launch Mail",
    0x010000A1: "Launch Media",
    KEY_MON_BRIGHTNESS_UP: "Monitor Brightness Up",
    KEY_MON_BRIGHTNESS_DOWN: "Monitor Brightness Down",
    KEY_KEYBOARD_LIGHT_ON_OFF: "Keyboard Light On/Off",
    KEY_KEYBOARD_BRIGHTNESS_UP: "Keyboard Brightness Up",
    KEY_KEYBOARD_BRIGHTNESS_DOWN: "Keyboard Brightness Down",
    0x010000B7: "Power Off",
    0x010000B8: "Wake Up",
    0x010000B9: "Eject",
    KEY_SCREENSAVER: "Screensaver",
    0x010000BB: "WWW",
    0x010000BC: "Memo",
    0x010000BD: "LightBulb",
    0x010000BE: "Shop",
    0x010000BF: "History",
    0x010000C0: "Add Favorite",
    0x010000C1: "Hot Links",
    0x010000C2: "Adjust Brightness",
    0x010000C5: "Media Rewind",
    KEY_CALCULATOR: "Calculator",
    0x010000CE: "Close",
    0x010000CF: "Copy",
    0x010000D0: "Cut",
    KEY_DISPLAY: "Display",
    0x010000D3: "Documents",
    0x010000D5: "Browser",
    0x010000D9: "Logoff",
    0x010000E2: "Paste",
    0x010000E3: "Phone",
    0x010000E4: "Calendar",
    0x010000E5: "Reply",
    0x010000E6: "Reload",
    0x010000E7: "Rotate Windows",
    0x010000EA: "Save",
    0x010000EB: "Send",
    0x010000EC: "Spellchecker",
    0x010000ED: "Split Screen",
    0x010000F0: "Terminal",
    0x010000F1: "Tools",
    0x010000F6: "Zoom In",
    0x010000F7: "Zoom Out",
    0x010000FA: "WebCam",
    0x010000FC: "Pictures",
    0x010000FD: "Music",
    0x010000FE: "Battery",
    0x010000FF: "Bluetooth",
    0x01000100: "Wireless",
    0x01000101: "Ultra Wide Band",
    0x01000102: "Media Fast Forward",
    0x01000103: "Audio Repeat",
    0x01000104: "Audio Random Play",
    0x01000105: "Subtitle",
    0x01000106: "Audio Cycle Track",
    0x01000108: "Hibernate",
    0x0100010B: "Power Down",
    0x0100010C: "Suspend",
    0x01000110: "Touchpad Toggle",
    0x01000111: "Touchpad On",
    0x01000112: "Touchpad Off",
    KEY_MIC_MUTE: "Microphone Mute",
    0x0100011A: "Guide",
    0x0100011B: "Info",
    0x0100011C: "Settings",
    0x0100011D: "Microphone Volume Up",
    0x0100011E: "Microphone Volume Down",
    0x0100011F: "Keyboard",
    0x01000120: "New",
    0x01000121: "Open",
    0x01000122: "Find",
    0x01000123: "Undo",
    0x01000124: "Redo",
    0x01020001: "Cancel",
    0x01020002: "Printer",
    0x01020003: "Execute",
    0x01020004: "Sleep",
    0x01020005: "Play",
    0x01020006: "Zoom",
    0x0102000A: "Exit",
    0x01100020: "Camera",
    0x01100021: "Camera Focus",
    0x01001103: "AltGr",
    0x01001120: "Multi_key",
    0x01001121: "Kanji",
    0x01001122: "Muhenkan",
    0x01001123: "Henkan",
    0x01001124: "Romaji",
    0x01001125: "Hiragana",
    0x01001126: "Katakana",
    0x01001127: "Hiragana Katakana",
    0x01001128: "Zenkaku",
    0x01001129: "Hankaku",
    0x0100112A: "Zenkaku Hankaku",
    0x01001131: "Hangul",
    0x01001134: "Hangul Hanja",
    0x0100117E: "Mode_switch",
}

for _fn_idx in range(1, 36):
    _CODE_TO_NAME[0x01000030 + (_fn_idx - 1)] = f"F{_fn_idx}"

for _launch_idx in range(10):
    _CODE_TO_NAME[0x010000A2 + _launch_idx] = f"Launch ({_launch_idx})"
for _launch_ch_idx, _ch in enumerate("ABCDEF"):
    _CODE_TO_NAME[0x010000AC + _launch_ch_idx] = f"Launch ({_ch})"
_CODE_TO_NAME[0x0100010E] = "Launch (G)"
_CODE_TO_NAME[0x0100010F] = "Launch (H)"

for _ascii_code in range(0x21, 0x7F):
    _ch = chr(_ascii_code)
    if "a" <= _ch <= "z":
        continue
    _CODE_TO_NAME[_ascii_code] = _ch

_NAME_TO_CODE: dict[str, int] = {name.lower(): code for code, name in _CODE_TO_NAME.items()}
_NAME_TO_CODE.update(
    {
        "escape": KEY_ESCAPE,
        "insert": KEY_INSERT,
        "delete": KEY_DELETE,
        "backspace": KEY_BACKSPACE,
        "pageup": KEY_PAGE_UP,
        "page up": KEY_PAGE_UP,
        "prior": KEY_PAGE_UP,
        "pagedown": KEY_PAGE_DOWN,
        "page down": KEY_PAGE_DOWN,
        "next": KEY_PAGE_DOWN,
        "printscreen": KEY_PRINT,
        "print screen": KEY_PRINT,
        "sys_req": KEY_SYSREQ,
        "control": KEY_CONTROL,
        "ctrl": KEY_CONTROL,
        "super": KEY_META,
        "win": KEY_META,
        "meta": KEY_META,
        "alt": KEY_ALT,
        "shift": KEY_SHIFT,
        "caps lock": KEY_CAPSLOCK,
        "num lock": KEY_NUMLOCK,
        "scroll lock": KEY_SCROLLLOCK,
        "volumedown": KEY_VOLUME_DOWN,
        "volumemute": KEY_VOLUME_MUTE,
        "volumeup": KEY_VOLUME_UP,
        "micmute": KEY_MIC_MUTE,
        "mic mute": KEY_MIC_MUTE,
        "monbrightnessup": KEY_MON_BRIGHTNESS_UP,
        "monbrightnessdown": KEY_MON_BRIGHTNESS_DOWN,
        "keyboardlightonoff": KEY_KEYBOARD_LIGHT_ON_OFF,
        "keyboardbrightnessup": KEY_KEYBOARD_BRIGHTNESS_UP,
        "keyboardbrightnessdown": KEY_KEYBOARD_BRIGHTNESS_DOWN,
        "screensaver": KEY_SCREENSAVER,
        "mediaplay": 0x01000080,
        "mediastop": 0x01000081,
        "mediaprevious": 0x01000082,
        "medianext": 0x01000083,
        "mediapause": 0x01000085,
        "mediatoggleplaypause": 0x01000086,
        "media play/pause": 0x01000086,
        "plus": ord("+"),
        "minus": ord("-"),
        "comma": ord(","),
        "period": ord("."),
        "slash": ord("/"),
        "backslash": ord("\\"),
        "quoteleft": ord("`"),
        "grave": ord("`"),
        "asciitilde": ord("~"),
        "exclam": ord("!"),
        "at": ord("@"),
        "numbersign": ord("#"),
        "dollar": ord("$"),
        "percent": ord("%"),
        "asciicircum": ord("^"),
        "ampersand": ord("&"),
        "asterisk": ord("*"),
        "parenleft": ord("("),
        "parenright": ord(")"),
    }
)


class KeySequenceError(ValueError):
    """Raised when a shortcut string or Qt keycode cannot be parsed."""


def _split_single_chord(chord: str) -> tuple[list[str], str]:
    """Split a single chord like 'Meta+Shift+F1' or 'Meta++' into (modifiers, base_key)."""
    s = chord.strip()
    if not s:
        raise KeySequenceError("Empty key sequence chord")
    if s == "+":
        return [], "+"

    trailing_plus = False
    if s.endswith("++"):
        trailing_plus = True
        s = s[:-2]

    raw_parts = [p.strip() for p in s.split("+")]
    if trailing_plus:
        mods = [p for p in raw_parts if p]
        return mods, "+"

    if any(not p for p in raw_parts):
        raise KeySequenceError(f"Malformed '+' delimiter in key sequence: {chord!r}")
    return raw_parts[:-1], raw_parts[-1]


def _chord_to_keycode(chord: str) -> int:
    mod_tokens, key_token = _split_single_chord(chord)
    mods = 0
    for m_tok in mod_tokens:
        bit = _MODIFIER_ALIASES.get(m_tok.lower())
        if bit is None:
            raise KeySequenceError(f"Unknown keyboard modifier {m_tok!r} in {chord!r}")
        mods |= bit

    if len(key_token) == 1:
        ch = key_token
        if "a" <= ch <= "z":
            ch = ch.upper()
        code = ord(ch)
        if 0x20 <= code <= 0x7E or 0xA0 <= code <= 0x0010FFFF:
            return mods | code

    lowered = key_token.lower()
    if lowered in _NAME_TO_CODE:
        return mods | _NAME_TO_CODE[lowered]

    raise KeySequenceError(f"Unknown key name {key_token!r} in {chord!r}")


def _keycode_to_chord(keycode: int) -> str:
    if keycode <= 0:
        raise KeySequenceError(f"Non-positive Qt keycode: {keycode}")
    mods = keycode & MODIFIER_MASK
    key = keycode & KEY_MASK
    if key == 0 or key == 0x01FFFFFF:
        raise KeySequenceError(f"Invalid base key in Qt keycode: 0x{keycode:08x}")

    parts: list[str] = []
    for bit, label in _MODIFIER_ORDER:
        if mods & bit:
            parts.append(label)

    if key in _CODE_TO_NAME:
        key_name = _CODE_TO_NAME[key]
    elif 0x21 <= key <= 0x7E:
        key_name = chr(key).upper()
    elif 0x80 <= key <= 0x0010FFFF:
        key_name = chr(key)
    else:
        raise KeySequenceError(f"Unmapped Qt base key: 0x{key:08x}")

    parts.append(key_name)
    return "+".join(parts)


def _split_chords(seq: str) -> list[str]:
    """Split an optional multi-chord QKeySequence ('Alt+B, Alt+F') while preserving single ',' key."""
    s = seq.strip()
    if not s or s.lower() == "none":
        return []
    if s == "," or s.endswith("+,"):
        return [s]
    # Multi-chord sequences in QKeySequence separate chords with ', ' (up to 4 chords)
    parts = [p.strip() for p in s.split(",")]
    if any(not p for p in parts):
        # Handle e.g. 'Ctrl+,' where comma is the trailing key
        repaired: list[str] = []
        i = 0
        raw = s.split(",")
        while i < len(raw):
            cur = raw[i].strip()
            if cur.endswith("+") and i + 1 < len(raw) and raw[i + 1].strip() == "":
                repaired.append(cur + ",")
                i += 2
            elif cur:
                repaired.append(cur)
                i += 1
            else:
                i += 1
        return repaired
    return parts


def seq_to_keycode(seq: str) -> int:
    """Convert a single-chord shortcut sequence (e.g. 'Meta+M') into its int32 Qt 6 keycode."""
    chords = _split_chords(seq)
    if not chords:
        return 0
    if len(chords) != 1:
        raise KeySequenceError(
            f"Multi-chord sequence {seq!r} requires seq_to_qkeysequence(), not single-int seq_to_keycode()"
        )
    return _chord_to_keycode(chords[0])


def keycode_to_seq(keycode: int) -> str:
    """Convert an int32 Qt 6 keycode back into its canonical PortableText string."""
    if keycode == 0:
        return ""
    return _keycode_to_chord(keycode)


def seq_to_qkeysequence(seq: str) -> list[int]:
    """Encode a QKeySequence string into the 4-int32 D-Bus array [k0, k1, k2, k3]."""
    chords = _split_chords(seq)
    if len(chords) > 4:
        raise KeySequenceError(f"QKeySequence supports at most 4 chords, got {len(chords)} in {seq!r}")
    codes = [_chord_to_keycode(c) for c in chords]
    while len(codes) < 4:
        codes.append(0)
    return codes


def qkeysequence_to_seq(codes: Sequence[int]) -> str:
    """Decode a 1..4 element int32 array from D-Bus into a canonical QKeySequence string."""
    active = [int(c) for c in codes if int(c) > 0 and (int(c) & KEY_MASK) != 0x01FFFFFF]
    if not active:
        return ""
    return ", ".join(_keycode_to_chord(c) for c in active)


def canonicalize_seq(seq: str) -> str:
    """Normalize aliases (Win -> Meta, Control -> Ctrl) and enforce Meta+Ctrl+Alt+Shift+<Key> order."""
    s = seq.strip()
    if not s or s.lower() == "none":
        return ""
    qseq = seq_to_qkeysequence(s)
    return qkeysequence_to_seq(qseq)


def explain_cyrillic_hazard(seq: str) -> str | None:
    """Return a human-readable explanation if `seq` breaks under active ru/ua layouts (KDE Bug #375518)."""
    s = seq.strip()
    if not s or s.lower() == "none":
        return None

    try:
        chords = _split_chords(s)
        codes = [_chord_to_keycode(c) for c in chords]
    except KeySequenceError as exc:
        return f"invalid key sequence ({exc})"

    for code in codes:
        mods = code & MODIFIER_MASK
        key = code & KEY_MASK

        # 1. Layout-invariant special/function/navigation/multimedia/modifier keys (>= 0x01000000) and Space
        if key >= 0x01000000 or key == KEY_SPACE:
            continue

        # 2. Unshifted ASCII digits 0..9 are layout-invariant; shifted digits fail on ru/ua (Shift+2 -> ", Shift+3 -> №)
        if 0x30 <= key <= 0x39:
            if mods & SHIFT_MODIFIER:
                return (
                    f"shifted digit '{chr(key)}' changes symbol across us/ru/ua layouts "
                    "(KDE Bug #375518; prefer Meta+Shift+F1..F12 or Meta+Alt+0..9)"
                )
            continue

        # 3. Latin A..Z uses KWin Wayland Latin keysym fallback when 'us' is first in kxkbrc
        if 0x41 <= key <= 0x5A:
            continue

        # 4. Punctuation / shifted-number symbols (!, @, #, $, `, /, [, ], etc.) or non-Latin chars
        sym = chr(key) if 0x21 <= key <= 0x0010FFFF else f"0x{key:x}"
        return (
            f"punctuation/non-Latin keysym '{sym}' shifts level or keysym under active ru/ua layouts "
            "(KDE Bug #375518)"
        )

    return None


def is_cyrillic_safe(seq: str) -> bool:
    """Return True iff `seq` works reliably on KWin Wayland regardless of active us/ru/ua layout."""
    return explain_cyrillic_hazard(seq) is None
