"""CLI entrypoint (`kensan-shortcuts` / `kensan shortcuts`) with `--json`, `--pretend`, and `--no-color`."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, TextIO

from . import SCHEMA_VERSION, VERSION
from .dbus_backend import DBusBackendError
from .engine import ShortcutsEngine
from .qtkeys import KeySequenceError
from .schema import VALID_GROUPS, SchemaValidationError, load_preset

_RESET = "\033[0m"
_BOLD = "\033[1m"
_CYAN = "\033[1;36m"
_GREEN = "\033[1;32m"
_YELLOW = "\033[1;33m"
_RED = "\033[1;31m"


def _use_color(stream: TextIO, no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR", "") != "":
        return False
    term = os.environ.get("TERM", "")
    if term in ("", "dumb", "unknown"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def _style(text: str, ansi: str, stream: TextIO, no_color: bool) -> str:
    if _use_color(stream, no_color):
        return f"{ansi}{text}{_RESET}"
    return text


def _emit_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stdout)


def _add_global_flags(parser: argparse.ArgumentParser, *, include_version: bool = False) -> None:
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
        help="Emit machine-readable JSON to stdout (diagnostics go to stderr)",
    )
    parser.add_argument(
        "--no-color",
        dest="no_color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Disable ANSI terminal colors (also honors NO_COLOR)",
    )
    parser.add_argument(
        "--offline",
        dest="offline",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Force offline KConfig backend (~/.config/kglobalshortcutsrc)",
    )


def _add_pretend_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-p",
        "--pretend",
        "--dry-run",
        dest="pretend",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Preview changes without modifying files or mutating session D-Bus",
    )


def build_parser(prog: str = "kensan-shortcuts") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Declarative KDE Plasma 6 Wayland global shortcuts manager for Kensan Linux 0.0.5.",
    )
    _add_global_flags(parser, include_version=True)
    sub = parser.add_subparsers(dest="subcommand")

    # status
    p_status = sub.add_parser("status", help="Inspect backend, active preset, conflicts, XDG cascade, and kxkbrc")
    _add_global_flags(p_status)
    p_status.add_argument(
        "--check-cyrillic",
        action="store_true",
        help="Audit all active shortcuts for ru/ua layout safety even when Cyrillic is not in kxkbrc",
    )

    # list
    p_list = sub.add_parser("list", help="List active shortcuts from live D-Bus or kglobalshortcutsrc")
    _add_global_flags(p_list)
    p_list.add_argument("--group", choices=tuple(sorted(VALID_GROUPS)), help="Filter by preset group")
    p_list.add_argument("--component", help="Filter by kglobalaccel component ID")
    p_list.add_argument("--conflicts-only", action="store_true", help="Show only colliding key bindings")

    # bind
    p_bind = sub.add_parser("bind", help="Bind a global shortcut to an app, action, or custom command")
    _add_global_flags(p_bind)
    _add_pretend_flag(p_bind)
    p_bind.add_argument("--keys", required=True, help='Key sequence(s), e.g. "Meta+O" or "Meta+Alt+0"')
    target_grp = p_bind.add_mutually_exclusive_group(required=True)
    target_grp.add_argument("--desktop", help=".desktop service ID (e.g. org.kde.falkon.desktop)")
    target_grp.add_argument("--component", help="Runtime or service component ID (requires --action)")
    target_grp.add_argument("--command", help="Shell/executable command for custom .desktop shortcut")
    p_bind.add_argument("--action", help="Action ID (required with --component, optional with --desktop)")
    p_bind.add_argument("--name", help="Human-readable title (required with --command)")
    p_bind.add_argument("--id", dest="command_id", help="Optional custom command slug")
    p_bind.add_argument("--force", action="store_true", help="Override key collisions or Cyrillic hazard guard")

    # unbind
    p_unbind = sub.add_parser("unbind", help="Unbind a shortcut by key sequence or component/action")
    _add_global_flags(p_unbind)
    _add_pretend_flag(p_unbind)
    p_unbind.add_argument("--keys", help="Key sequence to unbind")
    p_unbind.add_argument("--component", help="Component ID (with --action)")
    p_unbind.add_argument("--action", help="Action ID (with --component)")
    p_unbind.add_argument(
        "--remove-command",
        action="store_true",
        help="Also delete Kensan-managed ~/.local/share/applications/kensan-cmd-*.desktop",
    )

    # preset
    p_preset = sub.add_parser("preset", help="List, inspect, or select declarative shortcut presets")
    _add_global_flags(p_preset)
    _add_pretend_flag(p_preset)
    p_preset.add_argument(
        "preset_action",
        nargs="?",
        choices=("list", "show", "use"),
        default="list",
        help="Preset sub-action (list | show | use)",
    )
    p_preset.add_argument("preset_name", nargs="?", help="Preset name (default, vim-tiling, minimal)")
    p_preset.add_argument("--apply", action="store_true", help="Apply preset immediately after selecting")
    p_preset.add_argument("--reset", action="store_true", help="Reset preset actions and clear user overrides")
    p_preset.add_argument("--merge-defaults", action="store_true", help="Strictly additive non-destructive merge")
    p_preset.add_argument("--force-steal", action="store_true", help="Steal keys occupied by other components")

    # apply
    p_apply = sub.add_parser("apply", help="Compute diff and apply preset + user overrides via D-Bus or offline")
    _add_global_flags(p_apply)
    _add_pretend_flag(p_apply)
    p_apply.add_argument("--preset", dest="preset_name", help="Preset name override (default: active preset)")
    p_apply.add_argument(
        "--merge-defaults",
        action="store_true",
        help="Additive mode: skip user-customized actions and never steal occupied keys",
    )
    p_apply.add_argument("--reset", action="store_true", help="Reset all preset-declared actions to preset defaults")
    p_apply.add_argument("--force-steal", action="store_true", help="Steal keys from colliding actions")

    # rollback
    p_rollback = sub.add_parser("rollback", help="List snapshots or restore kglobalshortcutsrc and shortcuts.toml")
    _add_global_flags(p_rollback)
    _add_pretend_flag(p_rollback)
    rb_grp = p_rollback.add_mutually_exclusive_group()
    rb_grp.add_argument("--list", action="store_true", help="List chronological backups")
    rb_grp.add_argument("--latest", action="store_true", help="Restore most recent snapshot")
    rb_grp.add_argument("--to", dest="backup_id", help="Restore a specific backup ID")

    # export
    p_export = sub.add_parser("export", help="Export declarative user shortcuts configuration to TOML")
    _add_global_flags(p_export)
    p_export.add_argument("-o", "--output", help="Write exported TOML to file instead of stdout")
    p_export.add_argument("--include-all", action="store_true", help="Include all active diffs against preset")

    # import
    p_import = sub.add_parser("import", help="Validate and import a declarative TOML shortcut file")
    _add_global_flags(p_import)
    _add_pretend_flag(p_import)
    p_import.add_argument("file", help="Path to TOML file to import")
    mode_grp = p_import.add_mutually_exclusive_group()
    mode_grp.add_argument("--merge", action="store_true", help="Merge with existing shortcuts.toml (default)")
    mode_grp.add_argument("--replace", action="store_true", help="Replace existing shortcuts.toml")
    p_import.add_argument("--force-steal", action="store_true", help="Steal keys from colliding actions")

    return parser


def _render_status_human(rep: dict[str, Any], *, no_color: bool) -> None:
    tag = _style("[kensan-shortcuts]", _CYAN, sys.stdout, no_color)
    title = _style("=== Kensan Plasma 6 Wayland Shortcuts Status ===", _BOLD, sys.stdout, no_color)
    print(f"{tag} {title}")
    print(f"  Backend:         {rep['backend']}")
    print(f"  Active Preset:   {rep['preset']}")
    print(f"  User Config:     {rep['user_config_path']} ({'present' if rep['user_config_exists'] else 'default'})")
    print(f"  Registry:        {rep['active_bindings']} active action(s) across {rep['total_components']} component(s)")
    print(f"  Backups:         {rep['backups_count']} snapshot(s)")

    kxkb = rep["kxkb"]
    layouts_str = ",".join(kxkb["layouts"]) if kxkb["layouts"] else "(unconfigured)"
    grp_str = ",".join(kxkb["grp_options"]) if kxkb["grp_options"] else "none"
    print(f"  Keyboard (XKB):  LayoutList={layouts_str} (grp={grp_str})")

    hw = rep.get("hardware_capabilities")
    if hw:
        print(f"  Hardware Model:  {hw.get('device_model', 'detected')}")

    for code, inv in rep["invariants"].items():
        if inv["status"] == "pass":
            badge = _style("PASS", _GREEN, sys.stdout, no_color)
            print(f"  [{badge}] {code}: {inv['message']}")
        else:
            badge = _style("FAIL", _RED, sys.stderr, no_color)
            print(f"  [{badge}] {code}: {inv['message']}", file=sys.stderr)
            for detail in inv.get("details", [])[:5]:
                print(f"         - {detail}", file=sys.stderr)


def _render_apply_human(rep: dict[str, Any], *, no_color: bool) -> None:
    tag = _style("[kensan-shortcuts]", _CYAN, sys.stdout, no_color)
    ptag = " " + _style("(pretend)", _YELLOW, sys.stdout, no_color) if rep["pretend"] else ""
    s = rep["summary"]
    print(
        f"{tag}{ptag} Preset '{rep['preset']}' via {rep['backend']}: "
        f"added={s['added']}, updated={s['updated']}, unchanged={s['unchanged']}, "
        f"skipped_user_custom={s['skipped_user_custom']}, conflicts={s['conflicts']}"
    )
    if rep.get("backup_path"):
        print(f"  Backup created: {rep['backup_path']}")
    for ch in rep["changes"]:
        op = ch["op"]
        old_s = ", ".join(ch["old_keys"]) or "none"
        new_s = ", ".join(ch["new_keys"]) or "none"
        print(f"  [{op:16s}] {ch['component']} :: {ch['action']}: {old_s} -> {new_s}")
    for w in rep.get("warnings", []):
        wbadge = _style("WARNING", _YELLOW, sys.stderr, no_color)
        print(f"{tag} {wbadge}: {w}", file=sys.stderr)
    if rep.get("relogin_recommended"):
        nbadge = _style("NOTICE", _YELLOW, sys.stderr, no_color)
        print(
            f"{tag} {nbadge}: Re-login to Plasma Wayland is recommended to activate newly registered services.",
            file=sys.stderr,
        )


def main(
    argv: list[str] | None = None,
    *,
    prog: str = "kensan-shortcuts",
    engine: ShortcutsEngine | None = None,
) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    json_requested = "--json" in raw_args
    no_color = "--no-color" in raw_args

    parser = build_parser(prog=prog)
    args = parser.parse_args(raw_args)

    json_mode = bool(getattr(args, "json_mode", False)) or json_requested
    no_color = bool(getattr(args, "no_color", False)) or no_color
    offline = bool(getattr(args, "offline", False))
    pretend = bool(getattr(args, "pretend", False))

    eng = engine or ShortcutsEngine(force_offline=offline)
    cmd = args.subcommand or "status"

    try:
        if cmd == "status":
            rep = eng.status(check_cyrillic=bool(getattr(args, "check_cyrillic", False)))
            if json_mode:
                _emit_json(rep)
            else:
                _render_status_human(rep, no_color=no_color)
            return 0 if rep["ok"] else 2

        if cmd == "list":
            backend, records = eng.read_active_registry()
            conflicts = eng.find_conflicts(records)
            if args.conflicts_only:
                payload = {
                    "schema_version": SCHEMA_VERSION,
                    "command": "list",
                    "ok": len(conflicts) == 0,
                    "backend": backend,
                    "conflicts_only": True,
                    "conflicts": conflicts,
                }
                if json_mode:
                    _emit_json(payload)
                elif not conflicts:
                    print("0 shortcut conflicts detected.")
                else:
                    for c in conflicts:
                        owners = ", ".join(f"{o['component']}/{o['action']}" for o in c["actions"])
                        print(f"{c['key']:24s} -> {owners}")
                return 0

            # Optional group map from active preset
            group_lookup: dict[tuple[str, str], str] = {}
            try:
                status_preset = (
                    load_preset("default", presets_dir=eng.presets_dir)
                )
                for b in status_preset.bindings:
                    group_lookup[(b.component, b.action)] = b.group
            except SchemaValidationError:
                pass

            rows: list[dict[str, Any]] = []
            for (comp, act), rec in sorted(records.items()):
                if not rec.keys:
                    continue
                if args.component and comp != args.component:
                    continue
                grp = "custom" if comp.startswith("kensan-cmd-") else group_lookup.get((comp, act), "")
                if args.group and grp != args.group:
                    continue
                rows.append(
                    {
                        "component": comp,
                        "action": act,
                        "kind": rec.kind,
                        "group": grp or None,
                        "keys": rec.keys,
                    }
                )

            if json_mode:
                _emit_json(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "command": "list",
                        "ok": True,
                        "backend": backend,
                        "count": len(rows),
                        "bindings": rows,
                        "conflicts": conflicts,
                    }
                )
            else:
                for r in rows:
                    k_str = ", ".join(r["keys"])
                    print(f"{r['component']:36s} {r['action']:34s} {k_str}")
            return 0

        if cmd == "bind":
            if args.component and not args.action:
                raise ValueError("--component requires --action ACT")
            rep = eng.bind(
                raw_keys=[args.keys],
                desktop_id=args.desktop,
                component=args.component,
                action=args.action,
                command_exec=args.command,
                command_name=args.name,
                command_id=args.command_id,
                pretend=pretend,
                force=bool(args.force),
            )
            if json_mode:
                _emit_json(rep)
            else:
                ptag = " (pretend)" if pretend else ""
                print(
                    f"[kensan-shortcuts]{ptag} Bound {rep['component']} :: {rep['action']} -> {', '.join(rep['keys'])}"
                )
                if rep.get("desktop_file"):
                    print(f"  Created desktop entry: {rep['desktop_file']}")
                for w in rep.get("warnings", []):
                    print(f"[kensan-shortcuts] WARNING: {w}", file=sys.stderr)
            return 0

        if cmd == "unbind":
            rep = eng.unbind(
                key_seq=args.keys,
                component=args.component,
                action=args.action,
                remove_command=bool(args.remove_command),
                pretend=pretend,
            )
            if json_mode:
                _emit_json(rep)
            else:
                ptag = " (pretend)" if pretend else ""
                print(
                    f"[kensan-shortcuts]{ptag} Unbound {rep['component']} :: {rep['action']} "
                    f"(was: {', '.join(rep['old_keys']) or 'none'})"
                )
                if rep.get("removed_command_desktop"):
                    print(f"  Removed command desktop file for {rep['component']}")
            return 0

        if cmd == "preset":
            sub_act = args.preset_action or "list"
            if sub_act == "list":
                presets = eng.list_presets_info()
                if json_mode:
                    _emit_json(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "command": "preset",
                            "subcommand": "list",
                            "ok": True,
                            "presets": [
                                {
                                    "name": p.name,
                                    "extends": p.extends,
                                    "description": p.description,
                                    "actions_count": len(p.bindings),
                                }
                                for p in presets
                            ],
                        }
                    )
                else:
                    for p in presets:
                        ext = f" (extends {p.extends})" if p.extends else ""
                        print(f"{p.name:14s} {len(p.bindings):2d} actions{ext} — {p.description}")
                return 0

            if not args.preset_name:
                raise ValueError(f"'preset {sub_act}' requires a preset NAME")

            if sub_act == "show":
                p = load_preset(args.preset_name, presets_dir=eng.presets_dir)
                if json_mode:
                    _emit_json(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "command": "preset",
                            "subcommand": "show",
                            "ok": True,
                            "preset": p.to_dict(),
                        }
                    )
                else:
                    print(f"Preset: {p.name} ({len(p.bindings)} actions) — {p.description}")
                    for b in p.bindings:
                        print(f"  [{b.group:9s}] {b.component:36s} {b.action:32s} -> {', '.join(b.keys) or 'none'}")
                return 0

            rep = eng.use_preset(
                args.preset_name,
                apply_now=bool(args.apply),
                pretend=pretend,
                reset=bool(args.reset),
                merge_defaults=bool(args.merge_defaults),
                force_steal=bool(args.force_steal),
            )
            if json_mode:
                _emit_json(rep)
            elif rep.get("command") == "apply":
                _render_apply_human(rep, no_color=no_color)
            else:
                ptag = " (pretend)" if pretend else ""
                print(f"[kensan-shortcuts]{ptag} Selected preset '{rep['preset']}' in {rep['user_config_path']}")
            return 0 if rep.get("ok", True) else 2

        if cmd == "apply":
            rep = eng.apply(
                preset_name=args.preset_name,
                pretend=pretend,
                merge_defaults=bool(args.merge_defaults),
                reset=bool(args.reset),
                force_steal=bool(args.force_steal),
            )
            if json_mode:
                _emit_json(rep)
            else:
                _render_apply_human(rep, no_color=no_color)
            return 0 if rep["ok"] else 2

        if cmd == "rollback":
            if args.list or (not args.latest and not args.backup_id):
                backups = eng.list_backups()
                if json_mode:
                    _emit_json(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "command": "rollback",
                            "subcommand": "list",
                            "ok": True,
                            "count": len(backups),
                            "backups": backups,
                        }
                    )
                elif not backups:
                    print("No shortcut backups recorded yet.")
                else:
                    for b in backups:
                        print(f"{b['backup_id']}  reason={b.get('reason', 'n/a')}")
                return 0

            rep = eng.rollback(
                backup_id=None if args.latest else args.backup_id,
                pretend=pretend,
            )
            if json_mode:
                _emit_json(rep)
            else:
                ptag = " (pretend)" if pretend else ""
                print(
                    f"[kensan-shortcuts]{ptag} Rolled back to snapshot {rep['restored_backup_id']} "
                    f"(backend={rep['backend']}, synced_actions={rep['synced_actions']})"
                )
            return 0

        if cmd == "export":
            toml_text, payload_dict = eng.export_toml(include_all=bool(args.include_all))
            out_path = Path(args.output) if args.output else None
            if out_path is not None:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(toml_text, encoding="utf-8")
            if json_mode:
                _emit_json(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "command": "export",
                        "ok": True,
                        "output_path": str(out_path) if out_path else None,
                        "toml": toml_text,
                        "data": payload_dict,
                    }
                )
            elif out_path is not None:
                print(f"[kensan-shortcuts] Exported shortcuts configuration to {out_path}")
            else:
                sys.stdout.write(toml_text)
            return 0

        if cmd == "import":
            rep = eng.import_toml(
                Path(args.file),
                pretend=pretend,
                replace=bool(args.replace),
                force_steal=bool(args.force_steal),
            )
            if json_mode:
                _emit_json(rep)
            elif rep.get("summary"):
                _render_apply_human(rep, no_color=no_color)
            else:
                print(
                    f"[kensan-shortcuts] (pretend) Validated import of '{args.file}' "
                    f"(preset={rep['preset']}, overrides={rep['imported_overrides']}, commands={rep['imported_commands']})"
                )
            return 0 if rep.get("ok", True) else 2

        raise ValueError(f"Unknown subcommand: {cmd}")

    except (SchemaValidationError, KeySequenceError, DBusBackendError, FileNotFoundError, ValueError) as exc:
        if json_mode:
            _emit_json(
                {
                    "schema_version": SCHEMA_VERSION,
                    "command": cmd,
                    "ok": False,
                    "error": str(exc),
                }
            )
        else:
            err_badge = _style("ERROR", _RED, sys.stderr, no_color)
            print(f"[kensan-shortcuts] {err_badge}: {exc}", file=sys.stderr)
        return 1


def run_entrypoint() -> int:
    try:
        return main()
    except KeyboardInterrupt:
        if "--json" in sys.argv[1:]:
            _emit_json({"schema_version": SCHEMA_VERSION, "ok": False, "error": "interrupted", "exit_code": 130})
        else:
            print("\n[kensan-shortcuts] Interrupted.", file=sys.stderr)
        return 130
