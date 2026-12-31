"""Plasma 6 `kglobalshortcutsrc` parser, serializer, and format auditor.

Strictly preserves KDE group hierarchy (`[services][*.desktop]`, `[$Version]`, `[$Triggers]`,
`_k_friendly_name`, and arbitrary user sections) while enforcing Plasma 6 serialization rules:
- `[services][*.desktop]`: bare tab-escaped sequences (`_launch=Meta+Return\\tCtrl+Alt+T` or `none`),
  never Plasma 5 3-field comma triplets (KDE Bug #484063).
- Runtime groups (`[kwin]`, `[plasmashell]`, `[kmix]`, etc.): 3-field `current,default,friendly_name`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import tempfile

from .qtkeys import KeySequenceError, canonicalize_seq

_HEADER_RE = re.compile(r"^(\[[^\r\n]+\])\s*$")
_BRACKET_PART_RE = re.compile(r"\[([^\[\]]+)\]")


@dataclass(slots=True)
class KConfigEntry:
    component: str
    action: str
    kind: str  # "service" | "runtime"
    keys: list[str]
    default_keys: list[str]
    friendly_name: str
    friendly_component: str = ""
    corrupted_service_triplet: bool = False


@dataclass(slots=True)
class _SectionBlock:
    header: str  # "" for preamble before first section, else exact '[...]' line
    groups: tuple[str, ...]
    lines: list[str] = field(default_factory=list)


def _parse_group_header(header_line: str) -> tuple[str, ...] | None:
    m = _HEADER_RE.match(header_line.strip())
    if not m:
        return None
    parts = _BRACKET_PART_RE.findall(m.group(1))
    if not parts:
        return None
    return tuple(parts)


def _split_tab_keys(field_val: str) -> list[str]:
    s = field_val.strip()
    if not s or s.lower() == "none":
        return []
    # KConfig escapes literal tabs as two characters '\t'; handle real '\x09' as well.
    normalized = s.replace("\t", "\\t")
    result: list[str] = []
    for raw_part in normalized.split("\\t"):
        token = raw_part.strip()
        if not token or token.lower() == "none":
            continue
        try:
            canon = canonicalize_seq(token)
        except KeySequenceError:
            canon = token
        if canon and canon not in result:
            result.append(canon)
    return result


def _join_tab_keys(keys: list[str]) -> str:
    cleaned = [k.strip() for k in keys if k and k.strip() and k.strip().lower() != "none"]
    if not cleaned:
        return "none"
    return "\\t".join(cleaned)


def _is_service_triplet_corrupted(raw_value: str) -> bool:
    """Detect Plasma 5 3-field comma triplets inside `[services][*.desktop]` (KDE Bug #484063)."""
    val = raw_value.strip()
    if "," not in val:
        return False
    # Legitimate single-key ',' or '+,' or multi-chord 'Alt+B, Alt+F' vs triplet 'seq,default,friendly'
    parts = val.split(",")
    if len(parts) >= 3:
        return True
    if len(parts) == 2 and parts[1].strip().lower() == "none":
        return True
    return False


def _load_blocks(text: str) -> list[_SectionBlock]:
    blocks: list[_SectionBlock] = [_SectionBlock(header="", groups=())]
    for raw_line in text.splitlines():
        groups = _parse_group_header(raw_line)
        if groups is not None:
            blocks.append(_SectionBlock(header=raw_line.strip(), groups=groups))
        else:
            blocks[-1].lines.append(raw_line)
    return blocks


def parse_kglobalshortcutsrc_text(text: str) -> dict[tuple[str, str], KConfigEntry]:
    """Parse `kglobalshortcutsrc` content into `(component, action) -> KConfigEntry`."""
    entries: dict[tuple[str, str], KConfigEntry] = {}
    blocks = _load_blocks(text)

    for blk in blocks:
        if not blk.groups:
            continue
        if blk.groups[0].startswith("$"):
            continue

        if len(blk.groups) == 2 and blk.groups[0] == "services":
            component = blk.groups[1]
            friendly_comp = component[: -len(".desktop")] if component.endswith(".desktop") else component
            for line in blk.lines:
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in line:
                    continue
                key_part, val_part = line.split("=", 1)
                action = key_part.strip()
                # Strip KConfig immutability markers like [$i] or [$d] from key name if present
                if "[$" in action:
                    action = action.split("[$", 1)[0].strip()
                if not action or action == "_k_friendly_name":
                    continue
                corrupted = _is_service_triplet_corrupted(val_part)
                raw_keys_str = val_part.split(",", 1)[0] if corrupted else val_part
                keys = _split_tab_keys(raw_keys_str)
                entries[(component, action)] = KConfigEntry(
                    component=component,
                    action=action,
                    kind="service",
                    keys=keys,
                    default_keys=[],
                    friendly_name=action,
                    friendly_component=friendly_comp,
                    corrupted_service_triplet=corrupted,
                )
        elif len(blk.groups) == 1:
            component = blk.groups[0]
            friendly_comp = component
            pending_rows: list[tuple[str, str]] = []
            for line in blk.lines:
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in line:
                    continue
                key_part, val_part = line.split("=", 1)
                action = key_part.strip()
                if "[$" in action:
                    action = action.split("[$", 1)[0].strip()
                if not action:
                    continue
                if action == "_k_friendly_name":
                    friendly_comp = val_part.strip() or component
                    continue
                pending_rows.append((action, val_part))

            for action, val_part in pending_rows:
                fields = val_part.split(",", 2)
                cur_str = fields[0] if len(fields) >= 1 else "none"
                def_str = fields[1] if len(fields) >= 2 else "none"
                friendly_act = fields[2].strip() if len(fields) >= 3 else action
                entries[(component, action)] = KConfigEntry(
                    component=component,
                    action=action,
                    kind="runtime",
                    keys=_split_tab_keys(cur_str),
                    default_keys=_split_tab_keys(def_str),
                    friendly_name=friendly_act,
                    friendly_component=friendly_comp,
                )

    return entries


def parse_kglobalshortcutsrc(path: Path) -> dict[tuple[str, str], KConfigEntry]:
    if not path.is_file():
        return {}
    return parse_kglobalshortcutsrc_text(path.read_text(encoding="utf-8", errors="replace"))


def audit_services_format(path: Path) -> list[str]:
    """Return list of corrupted `[services][*.desktop]` entries containing Plasma 5 triplets."""
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    issues: list[str] = []
    for blk in _load_blocks(text):
        if len(blk.groups) == 2 and blk.groups[0] == "services":
            comp = blk.groups[1]
            for line in blk.lines:
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in line:
                    continue
                act, val = line.split("=", 1)
                if _is_service_triplet_corrupted(val):
                    issues.append(
                        f"[services][{comp}] '{act.strip()}={val.strip()}' contains Plasma 5 comma triplet (KDE Bug #484063)"
                    )
    return issues


@dataclass(slots=True)
class KConfigMutation:
    component: str
    action: str
    kind: str  # "service" | "runtime"
    keys: list[str]
    friendly_component: str = ""
    friendly_action: str = ""


def apply_mutations_to_text(existing_text: str, mutations: list[KConfigMutation]) -> str:
    """Apply shortcut mutations to `kglobalshortcutsrc` text without disturbing unrelated sections."""
    blocks = _load_blocks(existing_text)
    block_by_groups: dict[tuple[str, ...], _SectionBlock] = {}
    for blk in blocks:
        if blk.groups and blk.groups not in block_by_groups:
            block_by_groups[blk.groups] = blk

    for mut in mutations:
        target_groups = ("services", mut.component) if mut.kind == "service" else (mut.component,)
        header = (
            f"[services][{mut.component}]"
            if mut.kind == "service"
            else f"[{mut.component}]"
        )
        blk = block_by_groups.get(target_groups)
        if blk is None:
            # Ensure blank separator line before newly appended section
            if blocks and (blocks[-1].header or blocks[-1].lines):
                if not blocks[-1].lines or blocks[-1].lines[-1].strip() != "":
                    blocks[-1].lines.append("")
            blk = _SectionBlock(header=header, groups=target_groups, lines=[])
            if mut.kind == "runtime" and mut.friendly_component:
                blk.lines.append(f"_k_friendly_name={mut.friendly_component}")
            blocks.append(blk)
            block_by_groups[target_groups] = blk

        cur_encoded = _join_tab_keys(mut.keys)
        updated_existing = False
        insert_idx = len(blk.lines)
        while insert_idx > 0 and blk.lines[insert_idx - 1].strip() == "":
            insert_idx -= 1

        for idx, line in enumerate(blk.lines):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in line:
                continue
            key_part, val_part = line.split("=", 1)
            act_name = key_part.strip()
            if "[$" in act_name:
                act_name = act_name.split("[$", 1)[0].strip()
            if act_name != mut.action:
                continue

            if mut.kind == "service":
                blk.lines[idx] = f"{mut.action}={cur_encoded}"
            else:
                fields = val_part.split(",", 2)
                def_field = fields[1] if len(fields) >= 2 else cur_encoded
                friendly_field = (
                    fields[2].strip()
                    if len(fields) >= 3 and fields[2].strip()
                    else (mut.friendly_action or mut.action)
                )
                blk.lines[idx] = f"{mut.action}={cur_encoded},{def_field},{friendly_field}"
            updated_existing = True
            break

        if not updated_existing:
            if mut.kind == "service":
                new_line = f"{mut.action}={cur_encoded}"
            else:
                friendly_act = mut.friendly_action or mut.action
                new_line = f"{mut.action}={cur_encoded},{cur_encoded},{friendly_act}"
            blk.lines.insert(insert_idx, new_line)

    out_lines: list[str] = []
    for blk in blocks:
        if blk.header:
            out_lines.append(blk.header)
        out_lines.extend(blk.lines)

    rendered = "\n".join(out_lines)
    if rendered and not rendered.endswith("\n"):
        rendered += "\n"
    return rendered


def write_text_atomic(path: Path, content: str, *, mode: int = 0o600) -> None:
    """Atomically write UTF-8 content via `tempfile` + `fsync` + `os.replace`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    preserved_mode = mode
    if path.is_file():
        try:
            preserved_mode = path.stat().st_mode & 0o777
        except OSError:
            pass

    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent), text=True)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, preserved_mode)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def write_bytes_atomic(path: Path, payload: bytes, *, mode: int = 0o600) -> None:
    """Atomically restore raw bytes (used for byte-exact backup rollback)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    preserved_mode = mode
    if path.is_file():
        try:
            preserved_mode = path.stat().st_mode & 0o777
        except OSError:
            pass

    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, preserved_mode)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def apply_mutations_offline(path: Path, mutations: list[KConfigMutation]) -> None:
    """Read `kglobalshortcutsrc` (if present), apply mutations, and atomically replace."""
    existing = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    updated = apply_mutations_to_text(existing, mutations)
    write_text_atomic(path, updated)
