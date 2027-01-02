"""Unit tests for app-kensan/kensan-shortcuts-0.0.5 (pure stdlib, 0 root privileges required)."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/app-kensan/kensan-lib/files"))
sys.path.insert(0, str(ROOT / "overlay/app-kensan/kensan-shortcuts/files"))

from kensan_shortcuts.cli import main as cli_main
from kensan_shortcuts.dbus_backend import (
    DBusShortcutBackend,
    LOAD_FLAG_NO_AUTOLOADING,
    format_action_id,
    format_qkeysequence,
    format_qkeysequence_list,
    parse_gvariant,
)
from kensan_shortcuts.engine import (
    MAX_BACKUPS,
    ShortcutsEngine,
    check_preset_against_plasma67,
)
from kensan_shortcuts.kconfig_backend import (
    KConfigMutation,
    apply_mutations_to_text,
    audit_services_format,
    parse_kglobalshortcutsrc_text,
)
from kensan_shortcuts.qtkeys import (
    KEY_CALCULATOR,
    KEY_DISPLAY,
    KEY_KEYBOARD_LIGHT_ON_OFF,
    KEY_META,
    KEY_MIC_MUTE,
    KEY_MON_BRIGHTNESS_DOWN,
    KEY_MON_BRIGHTNESS_UP,
    KEY_SCREENSAVER,
    KEY_SEARCH,
    KEY_VOLUME_DOWN,
    KEY_VOLUME_MUTE,
    KEY_VOLUME_UP,
    META_MODIFIER,
    canonicalize_seq,
    is_cyrillic_safe,
    keycode_to_seq,
    seq_to_keycode,
    seq_to_qkeysequence,
)
from kensan_shortcuts.schema import (
    SchemaValidationError,
    dump_toml,
    list_presets,
    load_preset,
)

PRESETS_DIR = ROOT / "overlay/app-kensan/kensan-shortcuts/files/presets"
KGLOBALACCEL_OVERRIDES_DIR = ROOT / "overlay/app-kensan/kensan-shortcuts/files/kglobalaccel"


class TestKensanShortcutsPresetsAndPlasma67(unittest.TestCase):
    def test_load_all_three_presets_and_extends_resolution(self) -> None:
        presets = {p.name: p for p in list_presets(presets_dir=PRESETS_DIR)}
        self.assertEqual(set(presets.keys()), {"default", "vim-tiling", "minimal"})

        default_p = presets["default"]
        self.assertEqual(len(default_p.bindings), 51)
        self.assertEqual(sum(len(b.keys) for b in default_p.bindings), 66)
        self.assertIsNone(default_p.extends)

        vim_p = presets["vim-tiling"]
        self.assertEqual(vim_p.extends, "default")
        # 51 from default + 9 net new actions (4 Switch Window + 1 manage activities + 4 task manager entries)
        self.assertEqual(len(vim_p.bindings), 60)
        vim_map = {(b.component, b.action): b.keys for b in vim_p.bindings}
        self.assertEqual(vim_map[("kwin", "Switch Window Right")], ["Meta+L"])
        self.assertEqual(vim_map[("ksmserver", "Lock Session")], ["Meta+Alt+L", "Screensaver"])
        self.assertEqual(vim_map[("kwin", "Window Close")], ["Meta+Q", "Alt+F4"])
        self.assertEqual(vim_map[("plasmashell", "manage activities")], ["Meta+Shift+A"])
        self.assertEqual(vim_map[("plasmashell", "activate task manager entry 1")], [])
        self.assertEqual(vim_map[("kwin", "Switch to Desktop 1")], ["Meta+1"])
        self.assertEqual(vim_map[("kwin", "Window to Desktop 1")], ["Meta+Alt+1", "Meta+Shift+F1"])
        # Inherited unchanged binding from default
        self.assertEqual(vim_map[("org.kde.konsole.desktop", "_launch")], ["Meta+Return", "Ctrl+Alt+T"])

        min_p = presets["minimal"]
        self.assertEqual(len(min_p.bindings), 7)

    def test_zero_collisions_with_plasma67_stock_map(self) -> None:
        for name in ("default", "vim-tiling", "minimal"):
            preset = load_preset(name, presets_dir=PRESETS_DIR)
            collisions = check_preset_against_plasma67(preset)
            self.assertEqual(
                collisions,
                [],
                f"Preset '{name}' collided with stock Plasma 6.7 map: {collisions}",
            )

    def test_dump_toml_roundtrip_and_cycle_guard(self) -> None:
        default_p = load_preset("default", presets_dir=PRESETS_DIR)
        serialized = dump_toml(default_p.to_dict())
        parsed_back = tomllib.loads(serialized)
        self.assertEqual(parsed_back["name"], "default")
        self.assertEqual(len(parsed_back["bindings"]), 51)

        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            (pdir / "a.toml").write_text('schema_version = 1\nname = "a"\nextends = "b"\n', encoding="utf-8")
            (pdir / "b.toml").write_text('schema_version = 1\nname = "b"\nextends = "a"\n', encoding="utf-8")
            with self.assertRaises(SchemaValidationError):
                load_preset("a", presets_dir=pdir)


class TestQtKeysAndCyrillicValidator(unittest.TestCase):
    def test_exact_qt6_keycodes_and_bidirectional_roundtrip(self) -> None:
        self.assertEqual(META_MODIFIER, 0x10000000)
        self.assertEqual(seq_to_keycode("Meta+M"), 268435533)
        self.assertEqual(keycode_to_seq(268435533), "Meta+M")

        self.assertEqual(seq_to_keycode("Meta+Ctrl"), 285212705)
        self.assertEqual(seq_to_keycode("Meta+Control"), 285212705)
        self.assertEqual(keycode_to_seq(285212705), "Meta+Ctrl")

        self.assertEqual(seq_to_keycode("Meta"), KEY_META)
        self.assertEqual(keycode_to_seq(KEY_META), "Meta")

        expected_constants = {
            "Volume Up": KEY_VOLUME_UP,
            "Volume Down": KEY_VOLUME_DOWN,
            "Volume Mute": KEY_VOLUME_MUTE,
            "Microphone Mute": KEY_MIC_MUTE,
            "Monitor Brightness Up": KEY_MON_BRIGHTNESS_UP,
            "Monitor Brightness Down": KEY_MON_BRIGHTNESS_DOWN,
            "Keyboard Light On/Off": KEY_KEYBOARD_LIGHT_ON_OFF,
            "Calculator": KEY_CALCULATOR,
            "Screensaver": KEY_SCREENSAVER,
            "Display": KEY_DISPLAY,
            "Search": KEY_SEARCH,
        }
        for label, code in expected_constants.items():
            self.assertEqual(seq_to_keycode(label), code)
            self.assertEqual(keycode_to_seq(code), label)

        self.assertEqual(seq_to_qkeysequence("Meta+M"), [268435533, 0, 0, 0])
        self.assertEqual(
            canonicalize_seq("Shift+Alt+Control+Win+f1"),
            "Meta+Ctrl+Alt+Shift+F1",
        )

        # Round-trip every single key across all 3 presets
        for preset in list_presets(presets_dir=PRESETS_DIR):
            for b in preset.bindings:
                for k in b.keys:
                    code = seq_to_keycode(k)
                    self.assertEqual(keycode_to_seq(code), k)

    def test_cyrillic_safety_validator(self) -> None:
        unsafe_samples = [
            "Meta+!",
            "Meta+@",
            "Meta+#",
            "Meta+$",
            "Meta+Shift+1",
            "Meta+Shift+2",
            "Meta+Shift+3",
            "Meta+Shift+4",
            "Meta+`",
            "Meta+/",
            "Meta+[",
        ]
        for seq in unsafe_samples:
            self.assertFalse(is_cyrillic_safe(seq), f"Expected {seq!r} to be rejected as Cyrillic-unsafe")

        safe_samples = [
            "Meta+Shift+F1",
            "Meta+Shift+F2",
            "Meta+Shift+F3",
            "Meta+Shift+F4",
            "Meta+Alt+1",
            "Meta+Alt+2",
            "Meta+Alt+3",
            "Meta+Alt+4",
            "Meta+1",
            "Meta+Return",
            "Meta+M",
            "Meta+Space",
            "Shift+Print",
            "Meta",
            "Keyboard Light On/Off",
        ]
        for seq in safe_samples:
            self.assertTrue(is_cyrillic_safe(seq), f"Expected {seq!r} to pass Cyrillic safety check")


class TestKConfigBackendAndRollback(unittest.TestCase):
    def test_kconfig_serialization_preserves_sections_and_formats(self) -> None:
        sample = (
            "[$Version]\n"
            "update_info=spectacle_new.upd:spectacle-shortcuts\n"
            "\n"
            "[$Triggers]\n"
            "LastTrigger=2026-12-30\n"
            "\n"
            "[kwin]\n"
            "_k_friendly_name=KWin\n"
            "Overview=Meta+W,Meta+W,Toggle Overview\n"
            "Window Maximize=Meta+PgUp,Meta+PgUp,Maximize Window\n"
            "Custom User Action=Meta+U,none,Custom User Action\n"
            "\n"
            "[services][org.kde.konsole.desktop]\n"
            "_launch=Ctrl+Alt+T\n"
            "\n"
            "[yakuake]\n"
            "_k_friendly_name=Yakuake\n"
            "toggle-window-state=F12,F12,Open/Retract Yakuake\n"
        )

        mutated = apply_mutations_to_text(
            sample,
            [
                KConfigMutation(
                    component="org.kde.konsole.desktop",
                    action="_launch",
                    kind="service",
                    keys=["Meta+Return", "Ctrl+Alt+T"],
                    friendly_component="Konsole",
                    friendly_action="Konsole",
                ),
                KConfigMutation(
                    component="org.kde.falkon.desktop",
                    action="_launch",
                    kind="service",
                    keys=["Meta+B"],
                    friendly_component="Falkon",
                    friendly_action="Falkon",
                ),
                KConfigMutation(
                    component="kwin",
                    action="Window Maximize",
                    kind="runtime",
                    keys=["Meta+F", "Meta+PgUp"],
                    friendly_component="KWin",
                    friendly_action="Maximize Window",
                ),
            ],
        )

        # 1. Bare format in [services][*] (zero commas / triplets!)
        self.assertIn("[services][org.kde.konsole.desktop]\n_launch=Meta+Return\\tCtrl+Alt+T\n", mutated)
        self.assertIn("[services][org.kde.falkon.desktop]\n_launch=Meta+B\n", mutated)
        # 2. 3-field format in [kwin] preserving default & friendly_name
        self.assertIn("Window Maximize=Meta+F\\tMeta+PgUp,Meta+PgUp,Maximize Window\n", mutated)
        # 3. Preserved [$Version], [$Triggers], user action, and [yakuake]
        self.assertIn("[$Version]\nupdate_info=spectacle_new.upd:spectacle-shortcuts\n", mutated)
        self.assertIn("[$Triggers]\nLastTrigger=2026-12-30\n", mutated)
        self.assertIn("Custom User Action=Meta+U,none,Custom User Action\n", mutated)
        self.assertIn("[yakuake]\n_k_friendly_name=Yakuake\ntoggle-window-state=F12,F12,Open/Retract Yakuake\n", mutated)

        parsed = parse_kglobalshortcutsrc_text(mutated)
        self.assertEqual(parsed[("org.kde.konsole.desktop", "_launch")].keys, ["Meta+Return", "Ctrl+Alt+T"])
        self.assertEqual(parsed[("kwin", "Window Maximize")].keys, ["Meta+F", "Meta+PgUp"])
        self.assertEqual(parsed[("kwin", "Window Maximize")].default_keys, ["Meta+PgUp"])

    def test_audit_services_format_detects_plasma5_triplets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "kglobalshortcutsrc"
            p.write_text(
                "[services][org.kde.konsole.desktop]\n"
                "_launch=Meta+Return,Meta+Return,Konsole\n",
                encoding="utf-8",
            )
            issues = audit_services_format(p)
            self.assertEqual(len(issues), 1)
            self.assertIn("Bug #484063", issues[0])

    def test_offline_merge_defaults_custom_commands_and_byte_exact_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            cfg_home = base / "config"
            data_home = base / "data"
            state_home = base / "state"
            share_cascade = base / "kensan-defaults/share"
            usr_share = base / "usr/share"
            cfg_home.mkdir(parents=True)
            (share_cascade / "kglobalaccel").mkdir(parents=True)
            (usr_share / "kglobalaccel").mkdir(parents=True)

            # Copy Kensan desktop overrides into simulated cascade
            for f in KGLOBALACCEL_OVERRIDES_DIR.glob("*.desktop"):
                dest = share_cascade / "kglobalaccel" / f.name
                dest.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
                os.chmod(dest, 0o755)

            initial_bytes = (
                "[$Version]\n"
                "update_info=kde.upd:v6\n"
                "\n"
                "[kwin]\n"
                "_k_friendly_name=KWin\n"
                "Overview=Meta+Tab,Meta+W,Toggle Overview\n"
                "Window Maximize=Meta+PgUp,Meta+PgUp,Maximize Window\n"
                "\n"
                "[yakuake]\n"
                "toggle-window-state=F12,F12,Open/Retract Yakuake\n"
            ).encode("utf-8")
            kcfg_file = cfg_home / "kglobalshortcutsrc"
            kcfg_file.write_bytes(initial_bytes)

            (cfg_home / "kxkbrc").write_text(
                "[Layout]\nLayoutList=us,ru\nOptions=grp:alt_shift_toggle\n",
                encoding="utf-8",
            )

            eng = ShortcutsEngine(
                config_home=cfg_home,
                data_home=data_home,
                state_home=state_home,
                xdg_data_dirs=f"{share_cascade}:{usr_share}",
                xdg_config_dirs=str(cfg_home),
                presets_dir=PRESETS_DIR,
                force_offline=True,
            )

            # Additive merge-defaults must skip user-customized Overview (Meta+Tab) AND skip Meta+Space (grp:*)
            res = eng.apply(preset_name="default", pretend=False, merge_defaults=True)
            self.assertTrue(res["ok"])
            self.assertGreaterEqual(res["summary"]["skipped_user_custom"], 2)

            after_apply = parse_kglobalshortcutsrc_text(kcfg_file.read_text(encoding="utf-8"))
            self.assertEqual(after_apply[("kwin", "Overview")].keys, ["Meta+Tab"])
            self.assertEqual(after_apply[("kwin", "Window Maximize")].keys, ["Meta+F", "Meta+PgUp"])
            self.assertNotIn(("KDE Keyboard Layout Switcher", "Switch to Next Keyboard Layout"), after_apply)
            self.assertEqual(after_apply[("yakuake", "toggle-window-state")].keys, ["F12"])

            # Custom command bind (chmod 0755) and unbind --remove-command
            bind_rep = eng.bind(
                raw_keys=["Meta+Alt+0"],
                command_exec="/bin/true",
                command_name="Kensan Smoke",
                pretend=False,
            )
            self.assertTrue(bind_rep["ok"])
            cmd_desktop = Path(bind_rep["desktop_file"])
            self.assertTrue(cmd_desktop.is_file())
            self.assertEqual(cmd_desktop.stat().st_mode & 0o777, 0o755)
            self.assertIn("X-KDE-GlobalAccel-CommandShortcut=true", cmd_desktop.read_text(encoding="utf-8"))

            unbind_rep = eng.unbind(key_seq="Meta+Alt+0", remove_command=True, pretend=False)
            self.assertTrue(unbind_rep["removed_command_desktop"])
            self.assertFalse(cmd_desktop.exists())

            # Rollback to the very first snapshot -> byte-exact match with initial_bytes!
            backups = eng.list_backups()
            oldest_id = backups[-1]["backup_id"]
            rb_rep = eng.rollback(backup_id=oldest_id, pretend=False)
            self.assertTrue(rb_rep["ok"])
            self.assertEqual(kcfg_file.read_bytes(), initial_bytes)
            self.assertFalse((cfg_home / "kensan/shortcuts.toml").exists())

            # Verify 20-backup rotation cap
            for idx in range(25):
                eng.create_backup(reason=f"rotation-test-{idx}")
            self.assertEqual(len(eng.list_backups()), MAX_BACKUPS)


class TestMockDBusBackend(unittest.TestCase):
    def test_gdbus_arguments_and_relogin_recommended_detection(self) -> None:
        calls: list[list[str]] = []
        activate_new_cmd = False

        def fake_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            method = cmd[cmd.index("--method") + 1]
            obj_path = cmd[cmd.index("--object-path") + 1]

            if method == "org.kde.KGlobalAccel.allComponents":
                paths = ["objectpath '/component/org_2ekde_2ekonsole_2edesktop'"]
                if activate_new_cmd:
                    paths.append("objectpath '/component/kensan_2dcmd_2dsmoke_2edesktop'")
                return subprocess.CompletedProcess(cmd, 0, f"([{', '.join(paths)}],)\n", "")

            if method == "org.kde.kglobalaccel.Component.allShortcutInfos":
                if "konsole" in obj_path:
                    # Ctrl+Alt+T = 201326676
                    out = (
                        "([('_launch', 'Konsole', 'org.kde.konsole.desktop', 'Konsole', "
                        "'default', 'Default Context', [201326676], [201326676])],)\n"
                    )
                    return subprocess.CompletedProcess(cmd, 0, out, "")
                return subprocess.CompletedProcess(cmd, 0, "(@a(ssssssaiai) [],)\n", "")

            if method == "org.kde.KGlobalAccel.setForeignShortcutKeys":
                return subprocess.CompletedProcess(cmd, 0, "()\n", "")

            if method == "org.kde.KGlobalAccel.doRegister":
                return subprocess.CompletedProcess(cmd, 0, "()\n", "")

            if method == "org.kde.KGlobalAccel.setShortcutKeys":
                return subprocess.CompletedProcess(cmd, 0, f"({cmd[-2]},)\n", "")

            if method == "org.kde.KGlobalAccel.shortcutKeys":
                aid = cmd[-1]
                if "org.kde.konsole.desktop" in aid:
                    # Meta+Return (285212676), Ctrl+Alt+T (201326676)
                    return subprocess.CompletedProcess(
                        cmd, 0, "([([285212676, 0, 0, 0],), ([201326676, 0, 0, 0],)],)\n", ""
                    )
                # Simulate unactivated newly created .desktop command returning empty keys until relogin
                return subprocess.CompletedProcess(cmd, 0, "(@a(ai) [],)\n", "")

            raise AssertionError(f"Unexpected gdbus method: {method}")

        dbus = DBusShortcutBackend(runner=fake_runner, gdbus_bin="/usr/bin/gdbus")
        self.assertTrue(dbus.is_available())
        reg = dbus.list_all_shortcuts()
        self.assertEqual(reg[("org.kde.konsole.desktop", "_launch")].keys, ["Ctrl+Alt+T"])

        # 1. Existing component uses setForeignShortcutKeys and passes post-verification
        relogin1, warn1 = dbus.apply_and_verify(
            component="org.kde.konsole.desktop",
            action="_launch",
            keys=["Meta+Return", "Ctrl+Alt+T"],
            already_registered=True,
            friendly_component="Konsole",
            friendly_action="Konsole",
        )
        self.assertFalse(relogin1)
        self.assertIsNone(warn1)
        foreign_calls = [c for c in calls if "org.kde.KGlobalAccel.setForeignShortcutKeys" in c]
        self.assertEqual(len(foreign_calls), 1)
        self.assertEqual(
            foreign_calls[0][-2],
            "['org.kde.konsole.desktop', '_launch', 'Konsole', 'Konsole']",
        )
        self.assertEqual(
            foreign_calls[0][-1],
            "[([285212676, 0, 0, 0],), ([201326676, 0, 0, 0],)]",
        )

        # 2. Newly registered custom command uses doRegister + setShortcutKeys(..., uint32 4)
        #    and sets relogin_recommended=True when shortcutKeys post-verification returns empty
        relogin2, warn2 = dbus.apply_and_verify(
            component="kensan-cmd-smoke.desktop",
            action="_launch",
            keys=["Meta+Alt+0"],
            already_registered=False,
            friendly_component="Kensan Smoke",
            friendly_action="Kensan Smoke",
            is_new_desktop_command=True,
        )
        self.assertTrue(relogin2)
        self.assertIsNotNone(warn2)
        set_calls = [c for c in calls if "org.kde.KGlobalAccel.setShortcutKeys" in c]
        self.assertEqual(len(set_calls), 1)
        self.assertEqual(set_calls[0][-1], f"uint32 {LOAD_FLAG_NO_AUTOLOADING}")
        self.assertEqual(format_qkeysequence_list([]), "@a(ai) []")
        self.assertEqual(format_qkeysequence("Meta+M"), "([268435533, 0, 0, 0],)")
        self.assertEqual(
            format_action_id("kwin", "Overview", "KWin", "Toggle Overview"),
            "['kwin', 'Overview', 'KWin', 'Toggle Overview']",
        )
        self.assertEqual(parse_gvariant("(@a(ai) [],)"), ([],))


class TestStatusInvariantsAndCLIJson(unittest.TestCase):
    def test_status_invariants_and_cli_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            cfg_home = base / "cfg"
            data_home = base / "data"
            state_home = base / "state"
            kensan_share = Path("/usr/share/kensan-defaults/share")
            local_share = base / "share"
            (local_share / "kglobalaccel").mkdir(parents=True)
            cfg_home.mkdir(parents=True)

            # Stage valid executable .desktop files so SHORTCUTS_BROKEN_DESKTOP_REF passes
            for name in (
                "org.kde.konsole.desktop",
                "google-chrome.desktop",
                "org.kde.falkon.desktop",
                "org.kde.kate.desktop",
                "org.kde.kcalc.desktop",
                "org.kde.dolphin.desktop",
                "org.kde.spectacle.desktop",
                "org.kde.plasma-systemmonitor.desktop",
                "org.kde.krunner.desktop",
            ):
                p = local_share / "kglobalaccel" / name
                p.write_text(
                    "[Desktop Entry]\nType=Application\nName=Test\nExec=/bin/true\n"
                    "Actions=RectangularRegionScreenShot;FullScreenScreenShot;ActiveWindowScreenShot;\n"
                    "[Desktop Action RectangularRegionScreenShot]\nName=R\nExec=/bin/true\n"
                    "[Desktop Action FullScreenScreenShot]\nName=F\nExec=/bin/true\n"
                    "[Desktop Action ActiveWindowScreenShot]\nName=A\nExec=/bin/true\n",
                    encoding="utf-8",
                )
                os.chmod(p, 0o755)

            (cfg_home / "kxkbrc").write_text(
                "[Layout]\nLayoutList=us,ua\nOptions=grp:alt_shift_toggle\n",
                encoding="utf-8",
            )

            eng = ShortcutsEngine(
                config_home=cfg_home,
                data_home=data_home,
                state_home=state_home,
                xdg_data_dirs=f"{local_share}:/usr/share",
                xdg_config_dirs=str(cfg_home),
                presets_dir=PRESETS_DIR,
                force_offline=True,
            )

            # Test CLI --pretend --json
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                rc = cli_main(
                    ["apply", "--preset", "default", "--merge-defaults", "--pretend", "--json"],
                    engine=eng,
                )
            self.assertEqual(rc, 0)
            payload = json.loads(out_buf.getvalue())
            self.assertEqual(payload["schema_version"], 1)
            self.assertEqual(payload["command"], "apply")
            self.assertTrue(payload["pretend"])
            self.assertEqual(sum(payload["summary"].values()), 51)

            # Apply minimal preset offline and verify all 6 invariants pass
            eng.apply(preset_name="minimal", pretend=False, merge_defaults=True)
            st_buf = io.StringIO()
            with redirect_stdout(st_buf):
                rc_st = cli_main(["status", "--check-cyrillic", "--json"], engine=eng)
            st_payload = json.loads(st_buf.getvalue())
            for inv_code in (
                "SHORTCUTS_CONFLICTS",
                "SHORTCUTS_SERVICES_FORMAT",
                "SHORTCUTS_BROKEN_DESKTOP_REF",
                "SHORTCUTS_CYRILLIC_HYGIENE",
            ):
                self.assertEqual(
                    st_payload["invariants"][inv_code]["status"],
                    "pass",
                    f"Invariant {inv_code} failed: {st_payload['invariants'][inv_code]}",
                )
            self.assertIn(rc_st, (0, 2))

            # Verify SHORTCUTS_CYRILLIC_HYGIENE catches non-us-first LayoutList and Meta+! bindings
            (cfg_home / "kxkbrc").write_text(
                "[Layout]\nLayoutList=ru,us\nOptions=grp:win_space_toggle\n",
                encoding="utf-8",
            )
            eng.bind(
                raw_keys=["Meta+!"],
                component="kwin",
                action="Window to Desktop 1",
                pretend=False,
                force=True,
            )
            bad_rep = eng.status(check_cyrillic=True)
            self.assertEqual(bad_rep["invariants"]["SHORTCUTS_CYRILLIC_HYGIENE"]["status"], "fail")
            self.assertFalse(bad_rep["kxkb"]["us_first"])
            self.assertGreaterEqual(len(bad_rep["kxkb"]["unsafe_bindings"]), 1)

    def test_export_import_kconf_migrate_kensan_delegate_and_uchigumo_sam(self) -> None:
        import importlib.machinery
        import importlib.util

        def _load_script_module(mod_name: str, script_path: Path):
            loader = importlib.machinery.SourceFileLoader(mod_name, str(script_path))
            spec = importlib.util.spec_from_loader(mod_name, loader)
            assert spec is not None
            module = importlib.util.module_from_spec(spec)
            loader.exec_module(module)
            return module

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            cfg_home = base / "cfg"
            data_home = base / "data"
            state_home = base / "state"
            cfg_home.mkdir()

            eng = ShortcutsEngine(
                config_home=cfg_home,
                data_home=data_home,
                state_home=state_home,
                presets_dir=PRESETS_DIR,
                force_offline=True,
            )
            eng.use_preset("vim-tiling", apply_now=True, pretend=False)
            eng.bind(
                raw_keys=["Meta+Alt+9"],
                command_exec="/bin/true",
                command_name="Audio Cycle",
                command_id="audio-cycle",
                pretend=False,
            )

            exported_toml, exported_dict = eng.export_toml(include_all=False)
            self.assertEqual(exported_dict["preset"], "vim-tiling")
            self.assertEqual(len(exported_dict["commands"]), 1)
            export_file = base / "exported.toml"
            export_file.write_text(exported_toml, encoding="utf-8")

            # Import into a fresh target environment
            eng2 = ShortcutsEngine(
                config_home=base / "cfg2",
                data_home=base / "data2",
                state_home=base / "state2",
                presets_dir=PRESETS_DIR,
                force_offline=True,
            )
            imp_rep = eng2.import_toml(export_file, pretend=False, replace=True)
            self.assertTrue(imp_rep["ok"])
            self.assertTrue((base / "data2/applications/kensan-cmd-audio-cycle.desktop").is_file())

            # Test `kensan shortcuts` thin delegate
            kensan_mod = _load_script_module(
                "kensan_cli_script",
                ROOT / "overlay/app-kensan/kensan/files/kensan",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_del = kensan_mod.main(["--json", "shortcuts", "preset", "list"])
            self.assertEqual(rc_del, 0)
            del_payload = json.loads(buf.getvalue())
            self.assertEqual(del_payload["command"], "preset")
            self.assertEqual(len(del_payload["presets"]), 3)

            # Test `kensan-shortcuts-migrate.py` one-shot additive migration + opt-out
            migrate_mod = _load_script_module(
                "kensan_shortcuts_migrate",
                ROOT / "overlay/app-kensan/kensan-shortcuts/files/kconf_update/kensan-shortcuts-migrate.py",
            )
            mig_cfg = base / "mig_cfg"
            mig_state = base / "mig_state"
            old_env = {
                k: os.environ.get(k)
                for k in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "DBUS_SESSION_BUS_ADDRESS")
            }
            try:
                os.environ["XDG_CONFIG_HOME"] = str(mig_cfg)
                os.environ["XDG_STATE_HOME"] = str(mig_state)
                os.environ["XDG_DATA_HOME"] = str(base / "mig_data")
                os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent/kensan-test-bus"
                self.assertEqual(migrate_mod.main(), 0)
                mig_log = mig_state / "kensan/shortcuts/migration-0.0.5.json"
                self.assertTrue(mig_log.is_file())
                log_data = json.loads(mig_log.read_text(encoding="utf-8"))
                self.assertEqual(log_data["migration_id"], "kensan-0.0.5-shortcuts-additive-init")

                # Second run with user shortcuts.toml present must skip immediately
                (mig_cfg / "kensan").mkdir(parents=True, exist_ok=True)
                (mig_cfg / "kensan/shortcuts.toml").write_text('schema_version = 1\npreset = "minimal"\n', encoding="utf-8")
                mig_log.unlink()
                self.assertEqual(migrate_mod.main(), 0)
                self.assertFalse(mig_log.exists())
            finally:
                for k, v in old_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

            # Test `uchigumo` SAM surface_aggregator_tabletsw sysfs check & hwdb discovery
            uchigumo_mod = _load_script_module(
                "uchigumo_cli_script",
                ROOT / "overlay/app-kensan/uchigumo/files/uchigumo",
            )
            fake_sam = base / "sam_devices"
            dev_node = fake_sam / "01:26:01:00:01"
            drv_target = base / "drivers/surface_aggregator_tablet_mode_switch"
            dev_node.mkdir(parents=True)
            drv_target.mkdir(parents=True)
            (dev_node / "driver").symlink_to(drv_target)
            sam_rep = uchigumo_mod._inspect_sam_tablet_mode(fake_sam)
            self.assertTrue(sam_rep["bus_present"])
            self.assertTrue(sam_rep["driver_bound"])
            self.assertEqual(sam_rep["devices"], ["01:26:01:00:01"])

            hw_sources = uchigumo_mod._discover_active_hwdb_files(
                {
                    "family": "surface",
                    "series": "surface-laptop-studio",
                    "model": "surface-laptop-studio-1964",
                },
                ROOT / "overlay/app-kensan/kensan-hardware/files",
            )
            # Only .hwdb.example exists for SLS 1964, so active .hwdb list must be empty
            self.assertEqual(hw_sources, [])


if __name__ == "__main__":
    unittest.main()
