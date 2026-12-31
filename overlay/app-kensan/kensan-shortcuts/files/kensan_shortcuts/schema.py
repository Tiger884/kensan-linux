"""TOML preset loader, schema validator, `extends` resolver, and deterministic TOML serializer."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import tomllib
from typing import Any

from . import SCHEMA_VERSION
from .qtkeys import KeySequenceError, canonicalize_seq, explain_cyrillic_hazard

SYSTEM_PRESETS_DIR = Path("/usr/share/kensan/shortcuts/presets")
VALID_GROUPS = frozenset({"launchers", "windows", "media", "custom"})
VALID_KINDS = frozenset({"service", "runtime"})
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


class SchemaValidationError(ValueError):
    """Raised when a preset or user shortcuts.toml violates schema v1 invariants."""


@dataclass(slots=True)
class PresetPolicy:
    cyrillic_safe_enforced: bool = True
    respect_existing_kxkb_toggle: bool = True
    manage_task_switcher: bool = False

    def to_dict(self) -> dict[str, bool]:
        return {
            "cyrillic_safe_enforced": self.cyrillic_safe_enforced,
            "respect_existing_kxkb_toggle": self.respect_existing_kxkb_toggle,
            "manage_task_switcher": self.manage_task_switcher,
        }


@dataclass(slots=True)
class BindingSpec:
    group: str
    kind: str
    component: str
    action: str
    keys: list[str]
    friendly_component: str = ""
    friendly_action: str = ""
    skip_if_kxkb_grp_set: bool = False

    def resolved_friendly_component(self) -> str:
        if self.friendly_component:
            return self.friendly_component
        if self.component.endswith(".desktop"):
            stem = self.component[: -len(".desktop")]
            return stem.rsplit(".", 1)[-1]
        return self.component

    def resolved_friendly_action(self) -> str:
        if self.friendly_action:
            return self.friendly_action
        if self.action == "_launch":
            return self.resolved_friendly_component()
        return self.action

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "group": self.group,
            "kind": self.kind,
            "component": self.component,
            "action": self.action,
        }
        if self.friendly_component:
            d["friendly_component"] = self.friendly_component
        if self.friendly_action:
            d["friendly_action"] = self.friendly_action
        d["keys"] = list(self.keys)
        if self.skip_if_kxkb_grp_set:
            d["skip_if_kxkb_grp_set"] = True
        return d


@dataclass(slots=True)
class PresetSpec:
    name: str
    description: str
    policy: PresetPolicy
    bindings: list[BindingSpec]
    extends: str | None = None
    source_path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "name": self.name,
        }
        if self.extends:
            d["extends"] = self.extends
        d["description"] = self.description
        d["policy"] = self.policy.to_dict()
        d["bindings"] = [b.to_dict() for b in self.bindings]
        return d


@dataclass(slots=True)
class CommandSpec:
    id: str
    name: str
    exec: str
    keys: list[str]

    @property
    def desktop_id(self) -> str:
        return f"kensan-cmd-{self.id}.desktop"

    def to_binding(self) -> BindingSpec:
        return BindingSpec(
            group="custom",
            kind="service",
            component=self.desktop_id,
            action="_launch",
            keys=list(self.keys),
            friendly_component=self.name,
            friendly_action=self.name,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "exec": self.exec,
            "keys": list(self.keys),
        }


@dataclass(slots=True)
class UserConfigSpec:
    preset: str = "default"
    overrides: list[BindingSpec] = field(default_factory=list)
    commands: list[CommandSpec] = field(default_factory=list)
    source_path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "preset": self.preset,
        }
        if self.overrides:
            ov_list: list[dict[str, Any]] = []
            for ov in self.overrides:
                item: dict[str, Any] = {
                    "kind": ov.kind,
                    "component": ov.component,
                    "action": ov.action,
                    "keys": list(ov.keys),
                }
                if ov.group and ov.group != "custom":
                    item["group"] = ov.group
                if ov.friendly_component:
                    item["friendly_component"] = ov.friendly_component
                if ov.friendly_action:
                    item["friendly_action"] = ov.friendly_action
                ov_list.append(item)
            data["overrides"] = ov_list
        if self.commands:
            data["commands"] = [c.to_dict() for c in self.commands]
        return data


def default_presets_dir() -> Path:
    """Resolve the active system presets directory, with repo fallback for uninstalled unit tests."""
    if SYSTEM_PRESETS_DIR.is_dir():
        return SYSTEM_PRESETS_DIR
    repo_candidate = Path(__file__).resolve().parents[1] / "presets"
    if repo_candidate.is_dir():
        return repo_candidate
    return SYSTEM_PRESETS_DIR


def _canonicalize_key_list(raw_keys: Any, *, context: str, enforce_cyrillic: bool) -> list[str]:
    if not isinstance(raw_keys, list):
        raise SchemaValidationError(f"{context}: 'keys' must be a list of strings")
    result: list[str] = []
    seen: set[str] = set()
    for item in raw_keys:
        if not isinstance(item, str):
            raise SchemaValidationError(f"{context}: key entry {item!r} must be a string")
        try:
            canon = canonicalize_seq(item)
        except KeySequenceError as exc:
            raise SchemaValidationError(f"{context}: invalid key sequence {item!r}: {exc}") from exc
        if not canon:
            continue
        if enforce_cyrillic:
            hazard = explain_cyrillic_hazard(canon)
            if hazard is not None:
                raise SchemaValidationError(f"{context}: Cyrillic-unsafe shortcut {canon!r}: {hazard}")
        if canon not in seen:
            seen.add(canon)
            result.append(canon)
    return result


def _parse_binding_entry(
    raw: Any,
    *,
    context: str,
    enforce_cyrillic: bool,
    default_group: str | None = None,
) -> BindingSpec:
    if not isinstance(raw, dict):
        raise SchemaValidationError(f"{context}: binding entry must be a TOML table")
    component = raw.get("component")
    action = raw.get("action")
    if not isinstance(component, str) or not component.strip():
        raise SchemaValidationError(f"{context}: 'component' must be a non-empty string")
    if not isinstance(action, str) or not action.strip():
        raise SchemaValidationError(f"{context}: 'action' must be a non-empty string")
    component = component.strip()
    action = action.strip()

    kind = raw.get("kind")
    if kind is None:
        kind = "service" if component.endswith(".desktop") else "runtime"
    if not isinstance(kind, str) or kind not in VALID_KINDS:
        raise SchemaValidationError(f"{context}: 'kind' must be one of {sorted(VALID_KINDS)}, got {kind!r}")
    if kind == "service" and not component.endswith(".desktop"):
        raise SchemaValidationError(
            f"{context}: service binding component {component!r} must end with '.desktop'"
        )

    group = raw.get("group", default_group)
    if not isinstance(group, str) or group not in VALID_GROUPS:
        raise SchemaValidationError(f"{context}: 'group' must be one of {sorted(VALID_GROUPS)}, got {group!r}")

    friendly_component = raw.get("friendly_component", "")
    friendly_action = raw.get("friendly_action", "")
    if not isinstance(friendly_component, str) or not isinstance(friendly_action, str):
        raise SchemaValidationError(f"{context}: friendly_* fields must be strings")

    skip_kxkb = raw.get("skip_if_kxkb_grp_set", False)
    if not isinstance(skip_kxkb, bool):
        raise SchemaValidationError(f"{context}: 'skip_if_kxkb_grp_set' must be a boolean")

    if "keys" not in raw:
        raise SchemaValidationError(f"{context}: missing required 'keys' list")
    keys = _canonicalize_key_list(
        raw["keys"],
        context=f"{context} ({component}/{action})",
        enforce_cyrillic=enforce_cyrillic,
    )
    return BindingSpec(
        group=group,
        kind=kind,
        component=component,
        action=action,
        keys=keys,
        friendly_component=friendly_component,
        friendly_action=friendly_action,
        skip_if_kxkb_grp_set=skip_kxkb,
    )


def validate_no_internal_collisions(bindings: list[BindingSpec], *, context: str) -> None:
    """Verify no two distinct actions within a resolved preset claim the same key sequence."""
    claimed: dict[str, tuple[str, str]] = {}
    for b in bindings:
        target = (b.component, b.action)
        for key in b.keys:
            prev = claimed.get(key)
            if prev is not None and prev != target:
                raise SchemaValidationError(
                    f"{context}: internal key collision on {key!r} between "
                    f"{prev[0]}/{prev[1]} and {b.component}/{b.action}"
                )
            claimed[key] = target


def _load_raw_preset_file(path: Path) -> dict[str, Any]:
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SchemaValidationError(f"Cannot read preset file '{path}': {exc}") from exc
    try:
        data = tomllib.loads(raw_text)
    except tomllib.TOMLDecodeError as exc:
        raise SchemaValidationError(f"Invalid TOML in '{path}': {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaValidationError(f"Preset '{path}' root must be a TOML table")
    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        raise SchemaValidationError(
            f"Preset '{path}': unsupported schema_version={version!r} (expected {SCHEMA_VERSION})"
        )
    return data


def load_preset(
    name_or_path: str | Path,
    *,
    presets_dir: Path | None = None,
    _chain: tuple[str, ...] = (),
) -> PresetSpec:
    """Load, validate, and resolve `extends` inheritance for a system or custom preset."""
    base_dir = presets_dir or default_presets_dir()
    if isinstance(name_or_path, Path) or "/" in str(name_or_path) or str(name_or_path).endswith(".toml"):
        path = Path(name_or_path)
        if not path.is_file() and (base_dir / str(name_or_path)).is_file():
            path = base_dir / str(name_or_path)
    else:
        path = base_dir / f"{name_or_path}.toml"

    if not path.is_file():
        raise SchemaValidationError(f"Preset '{name_or_path}' not found at '{path}'")

    data = _load_raw_preset_file(path)
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise SchemaValidationError(f"Preset '{path}': 'name' must be a non-empty string")
    name = name.strip()

    if name in _chain:
        cycle = " -> ".join((*_chain, name))
        raise SchemaValidationError(f"Cyclic preset inheritance detected: {cycle}")

    description = data.get("description", "")
    if not isinstance(description, str):
        raise SchemaValidationError(f"Preset '{name}': 'description' must be a string")

    extends = data.get("extends")
    if extends is not None and (not isinstance(extends, str) or not extends.strip()):
        raise SchemaValidationError(f"Preset '{name}': 'extends' must be a non-empty preset name")

    parent_spec: PresetSpec | None = None
    if extends:
        parent_spec = load_preset(extends.strip(), presets_dir=path.parent, _chain=(*_chain, name))

    raw_policy = data.get("policy")
    if raw_policy is not None and not isinstance(raw_policy, dict):
        raise SchemaValidationError(f"Preset '{name}': '[policy]' must be a TOML table")
    base_policy = parent_spec.policy if parent_spec else PresetPolicy()
    policy = PresetPolicy(
        cyrillic_safe_enforced=bool(
            (raw_policy or {}).get("cyrillic_safe_enforced", base_policy.cyrillic_safe_enforced)
        ),
        respect_existing_kxkb_toggle=bool(
            (raw_policy or {}).get("respect_existing_kxkb_toggle", base_policy.respect_existing_kxkb_toggle)
        ),
        manage_task_switcher=bool(
            (raw_policy or {}).get("manage_task_switcher", base_policy.manage_task_switcher)
        ),
    )

    if not policy.manage_task_switcher:
        pass

    raw_bindings = data.get("bindings", [])
    if not isinstance(raw_bindings, list):
        raise SchemaValidationError(f"Preset '{name}': 'bindings' must be an array of tables")

    own_bindings: list[BindingSpec] = []
    seen_own: set[tuple[str, str]] = set()
    for idx, entry in enumerate(raw_bindings):
        b = _parse_binding_entry(
            entry,
            context=f"preset '{name}' bindings[{idx}]",
            enforce_cyrillic=policy.cyrillic_safe_enforced,
        )
        if not policy.manage_task_switcher and b.component == "kwin" and b.action.startswith("Walk Through Windows"):
            raise SchemaValidationError(
                f"preset '{name}': modifying '{b.action}' violates manage_task_switcher=false policy"
            )
        key_pair = (b.component, b.action)
        if key_pair in seen_own:
            raise SchemaValidationError(
                f"preset '{name}': duplicate action {b.component}/{b.action} within same file"
            )
        seen_own.add(key_pair)
        own_bindings.append(b)

    if parent_spec is None:
        merged_bindings = own_bindings
    else:
        merged_bindings = [
            BindingSpec(
                group=pb.group,
                kind=pb.kind,
                component=pb.component,
                action=pb.action,
                keys=list(pb.keys),
                friendly_component=pb.friendly_component,
                friendly_action=pb.friendly_action,
                skip_if_kxkb_grp_set=pb.skip_if_kxkb_grp_set,
            )
            for pb in parent_spec.bindings
        ]
        index_map = {(b.component, b.action): i for i, b in enumerate(merged_bindings)}
        for ob in own_bindings:
            pair = (ob.component, ob.action)
            if pair in index_map:
                prev = merged_bindings[index_map[pair]]
                merged_bindings[index_map[pair]] = BindingSpec(
                    group=ob.group or prev.group,
                    kind=ob.kind or prev.kind,
                    component=ob.component,
                    action=ob.action,
                    keys=list(ob.keys),
                    friendly_component=ob.friendly_component or prev.friendly_component,
                    friendly_action=ob.friendly_action or prev.friendly_action,
                    skip_if_kxkb_grp_set=ob.skip_if_kxkb_grp_set or prev.skip_if_kxkb_grp_set,
                )
            else:
                index_map[pair] = len(merged_bindings)
                merged_bindings.append(ob)

    validate_no_internal_collisions(merged_bindings, context=f"preset '{name}'")
    return PresetSpec(
        name=name,
        description=description,
        policy=policy,
        bindings=merged_bindings,
        extends=extends.strip() if isinstance(extends, str) else None,
        source_path=path,
    )


def list_presets(*, presets_dir: Path | None = None) -> list[PresetSpec]:
    """Load and return all available system presets in deterministic order."""
    base_dir = presets_dir or default_presets_dir()
    if not base_dir.is_dir():
        return []
    preferred_order = {"default": 0, "vim-tiling": 1, "minimal": 2}
    files = sorted(
        base_dir.glob("*.toml"),
        key=lambda p: (preferred_order.get(p.stem, 99), p.stem),
    )
    return [load_preset(p, presets_dir=base_dir) for p in files]


def load_user_config(path: Path, *, enforce_cyrillic: bool = False) -> UserConfigSpec:
    """Load and validate `~/.config/kensan/shortcuts.toml`."""
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SchemaValidationError(f"Cannot read user config '{path}': {exc}") from exc
    try:
        data = tomllib.loads(raw_text)
    except tomllib.TOMLDecodeError as exc:
        raise SchemaValidationError(f"Invalid TOML in '{path}': {exc}") from exc

    version = data.get("schema_version", SCHEMA_VERSION)
    if version != SCHEMA_VERSION:
        raise SchemaValidationError(
            f"User config '{path}': unsupported schema_version={version!r} (expected {SCHEMA_VERSION})"
        )

    preset = data.get("preset", "default")
    if not isinstance(preset, str) or not preset.strip():
        raise SchemaValidationError(f"User config '{path}': 'preset' must be a non-empty string")

    raw_overrides = data.get("overrides", [])
    if not isinstance(raw_overrides, list):
        raise SchemaValidationError(f"User config '{path}': 'overrides' must be an array of tables")
    overrides = [
        _parse_binding_entry(
            item,
            context=f"'{path}' overrides[{idx}]",
            enforce_cyrillic=enforce_cyrillic,
            default_group="custom",
        )
        for idx, item in enumerate(raw_overrides)
    ]

    raw_commands = data.get("commands", [])
    if not isinstance(raw_commands, list):
        raise SchemaValidationError(f"User config '{path}': 'commands' must be an array of tables")
    commands: list[CommandSpec] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_commands):
        ctx = f"'{path}' commands[{idx}]"
        if not isinstance(item, dict):
            raise SchemaValidationError(f"{ctx}: command entry must be a table")
        cmd_id = item.get("id")
        cmd_name = item.get("name")
        cmd_exec = item.get("exec")
        if not isinstance(cmd_id, str) or not _SLUG_RE.match(cmd_id.strip()):
            raise SchemaValidationError(f"{ctx}: 'id' must match [a-z0-9][a-z0-9_-]*, got {cmd_id!r}")
        if not isinstance(cmd_name, str) or not cmd_name.strip():
            raise SchemaValidationError(f"{ctx}: 'name' must be a non-empty string")
        if not isinstance(cmd_exec, str) or not cmd_exec.strip():
            raise SchemaValidationError(f"{ctx}: 'exec' must be a non-empty command string")
        if "keys" not in item:
            raise SchemaValidationError(f"{ctx}: missing required 'keys' list")
        clean_id = cmd_id.strip()
        if clean_id in seen_ids:
            raise SchemaValidationError(f"{ctx}: duplicate command id {clean_id!r}")
        seen_ids.add(clean_id)
        keys = _canonicalize_key_list(
            item["keys"],
            context=f"{ctx} ({clean_id})",
            enforce_cyrillic=enforce_cyrillic,
        )
        commands.append(
            CommandSpec(
                id=clean_id,
                name=cmd_name.strip(),
                exec=cmd_exec.strip(),
                keys=keys,
            )
        )

    return UserConfigSpec(
        preset=preset.strip(),
        overrides=overrides,
        commands=commands,
        source_path=path,
    )


def _escape_toml_str(val: str) -> str:
    escaped = (
        val.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\b", "\\b")
        .replace("\f", "\\f")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _format_toml_value(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, str):
        return _escape_toml_str(val)
    if isinstance(val, list):
        return "[" + ", ".join(_format_toml_value(v) for v in val) + "]"
    raise TypeError(f"Unsupported TOML value type: {type(val).__name__}")


def dump_toml(data: dict[str, Any]) -> str:
    """Deterministic pure-stdlib TOML serializer for presets, exports, and user overrides."""
    lines: list[str] = []
    scalar_items: list[tuple[str, Any]] = []
    table_items: list[tuple[str, dict[str, Any]]] = []
    array_table_items: list[tuple[str, list[dict[str, Any]]]] = []

    for k, v in data.items():
        if v is None:
            continue
        if isinstance(v, dict):
            table_items.append((k, v))
        elif isinstance(v, list) and v and all(isinstance(el, dict) for el in v):
            array_table_items.append((k, v))
        elif isinstance(v, list) and not v and k in ("bindings", "overrides", "commands"):
            continue
        else:
            scalar_items.append((k, v))

    for k, v in scalar_items:
        lines.append(f"{k} = {_format_toml_value(v)}")

    for tbl_name, tbl_dict in table_items:
        if lines:
            lines.append("")
        lines.append(f"[{tbl_name}]")
        for tk, tv in tbl_dict.items():
            if tv is not None:
                lines.append(f"{tk} = {_format_toml_value(tv)}")

    for arr_name, arr_list in array_table_items:
        for entry in arr_list:
            if lines:
                lines.append("")
            lines.append(f"[[{arr_name}]]")
            for ek, ev in entry.items():
                if ev is not None:
                    lines.append(f"{ek} = {_format_toml_value(ev)}")

    return "\n".join(lines).rstrip("\n") + "\n"
