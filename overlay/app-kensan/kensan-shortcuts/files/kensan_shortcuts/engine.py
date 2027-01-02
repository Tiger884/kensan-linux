"""Core declarative diffing, conflict resolution, kxkbrc auditing, backup/rollback, and preset engine."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION
from .dbus_backend import DBusBackendError, DBusShortcutBackend
from .desktop_files import (
    DesktopServiceMeta,
    audit_broken_desktop_refs,
    audit_desktop_exec_perms,
    check_xdg_data_cascade,
    discover_desktop_catalog,
    read_envd_var,
    refresh_ksycoca,
    remove_custom_command_desktop,
    resolve_xdg_data_dirs,
    slugify_command_id,
    write_custom_command_desktop,
)
from .kconfig_backend import (
    KConfigMutation,
    apply_mutations_offline,
    audit_services_format,
    parse_kglobalshortcutsrc,
    write_bytes_atomic,
    write_text_atomic,
)
from .qtkeys import KeySequenceError, canonicalize_seq, explain_cyrillic_hazard
from .schema import (
    BindingSpec,
    CommandSpec,
    PresetSpec,
    SchemaValidationError,
    UserConfigSpec,
    default_presets_dir,
    dump_toml,
    list_presets,
    load_preset,
    load_user_config,
)

MAX_BACKUPS = 20
SYSTEM_HARDWARE_DIR = Path("/usr/share/kensan/hardware")

# Stock KDE Plasma 6.7 Wayland global shortcut baseline for conflict verification and additive merges.
PLASMA_67_STOCK_SHORTCUTS: dict[tuple[str, str], list[str]] = {
    # Launchers & services
    ("org.kde.konsole.desktop", "_launch"): ["Ctrl+Alt+T"],
    ("org.kde.dolphin.desktop", "_launch"): ["Meta+E"],
    ("org.kde.spectacle.desktop", "_launch"): ["Print", "Meta+Shift+S"],
    ("org.kde.spectacle.desktop", "RectangularRegionScreenShot"): ["Meta+Shift+Print"],
    ("org.kde.spectacle.desktop", "FullScreenScreenShot"): ["Shift+Print"],
    ("org.kde.spectacle.desktop", "ActiveWindowScreenShot"): ["Meta+Print"],
    ("org.kde.spectacle.desktop", "WindowUnderCursorScreenShot"): ["Meta+Ctrl+Print"],
    ("org.kde.spectacle.desktop", "RecordRegion"): ["Meta+Shift+R", "Meta+R"],
    ("org.kde.spectacle.desktop", "RecordScreen"): ["Meta+Alt+R"],
    ("org.kde.spectacle.desktop", "RecordWindow"): ["Meta+Ctrl+R"],
    ("org.kde.plasma-systemmonitor.desktop", "_launch"): ["Meta+Esc"],
    ("org.kde.kcalc.desktop", "_launch"): ["Calculator"],
    ("org.kde.krunner.desktop", "_launch"): ["Alt+Space", "Alt+F2", "Search"],
    ("org.kde.krunner.desktop", "RunClipboard"): ["Alt+Shift+F2"],
    ("org.kde.plasma.emojier.desktop", "_launch"): ["Meta+."],
    ("systemsettings.desktop", "_launch"): ["Tools"],
    # plasmashell
    ("plasmashell", "activate application launcher"): ["Meta", "Alt+F1"],
    ("plasmashell", "manage activities"): ["Meta+Q"],
    ("plasmashell", "stop current activity"): ["Meta+S"],
    ("plasmashell", "next activity"): ["Meta+A"],
    ("plasmashell", "previous activity"): ["Meta+Shift+A"],
    ("plasmashell", "clipboard_action"): ["Meta+Ctrl+X"],
    ("plasmashell", "show-on-screen-display"): ["Meta+V"],
    ("plasmashell", "cycle-panels"): ["Meta+Alt+P"],
    ("plasmashell", "show dashboard"): ["Ctrl+F12"],
    ("plasmashell", "activate task manager entry 1"): ["Meta+1"],
    ("plasmashell", "activate task manager entry 2"): ["Meta+2"],
    ("plasmashell", "activate task manager entry 3"): ["Meta+3"],
    ("plasmashell", "activate task manager entry 4"): ["Meta+4"],
    ("plasmashell", "activate task manager entry 5"): ["Meta+5"],
    ("plasmashell", "activate task manager entry 6"): ["Meta+6"],
    ("plasmashell", "activate task manager entry 7"): ["Meta+7"],
    ("plasmashell", "activate task manager entry 8"): ["Meta+8"],
    ("plasmashell", "activate task manager entry 9"): ["Meta+9"],
    ("plasmashell", "activate task manager entry 10"): ["Meta+0"],
    # Keyboard layout switcher
    ("KDE Keyboard Layout Switcher", "Switch to Next Keyboard Layout"): ["Meta+Alt+K"],
    ("KDE Keyboard Layout Switcher", "Switch to Last-Used Keyboard Layout"): ["Meta+Alt+L"],
    # KWin window & desktop management
    ("kwin", "Walk Through Windows"): ["Alt+Tab"],
    ("kwin", "Walk Through Windows (Reverse)"): ["Alt+Shift+Tab"],
    ("kwin", "Walk Through Windows of Current Application"): ["Meta+`"],
    ("kwin", "Walk Through Windows of Current Application (Reverse)"): ["Meta+~"],
    ("kwin", "Window Quick Tile Left"): ["Meta+Left"],
    ("kwin", "Window Quick Tile Right"): ["Meta+Right"],
    ("kwin", "Window Quick Tile Top"): ["Meta+Up"],
    ("kwin", "Window Quick Tile Bottom"): ["Meta+Down"],
    ("kwin", "Edit Tiles"): ["Meta+T"],
    ("kwin", "Overview"): ["Meta+W"],
    ("kwin", "Grid View"): ["Meta+G"],
    ("kwin", "Expose"): ["Ctrl+F9"],
    ("kwin", "ExposeAll"): ["Ctrl+F10", "Launch (C)"],
    ("kwin", "ExposeClass"): ["Ctrl+F7"],
    ("kwin", "Show Desktop"): ["Meta+D"],
    ("kwin", "Window Maximize"): ["Meta+PgUp"],
    ("kwin", "Window Minimize"): ["Meta+PgDown"],
    ("kwin", "Window Fullscreen"): [],
    ("kwin", "Window Close"): ["Alt+F4"],
    ("kwin", "Window Operations Menu"): ["Alt+F3"],
    ("kwin", "Kill Window"): ["Ctrl+Alt+Esc"],
    ("kwin", "Window to Next Screen"): ["Meta+Shift+Right"],
    ("kwin", "Window to Previous Screen"): ["Meta+Shift+Left"],
    ("kwin", "Switch Window Up"): ["Meta+Alt+Up"],
    ("kwin", "Switch Window Down"): ["Meta+Alt+Down"],
    ("kwin", "Switch Window Left"): ["Meta+Alt+Left"],
    ("kwin", "Switch Window Right"): ["Meta+Alt+Right"],
    ("kwin", "Switch One Desktop to the Left"): ["Meta+Ctrl+Left"],
    ("kwin", "Switch One Desktop to the Right"): ["Meta+Ctrl+Right"],
    ("kwin", "Switch One Desktop Up"): ["Meta+Ctrl+Up"],
    ("kwin", "Switch One Desktop Down"): ["Meta+Ctrl+Down"],
    ("kwin", "Window One Desktop to the Left"): ["Meta+Ctrl+Shift+Left"],
    ("kwin", "Window One Desktop to the Right"): ["Meta+Ctrl+Shift+Right"],
    ("kwin", "Window One Desktop Up"): ["Meta+Ctrl+Shift+Up"],
    ("kwin", "Window One Desktop Down"): ["Meta+Ctrl+Shift+Down"],
    ("kwin", "Switch to Desktop 1"): ["Ctrl+F1"],
    ("kwin", "Switch to Desktop 2"): ["Ctrl+F2"],
    ("kwin", "Switch to Desktop 3"): ["Ctrl+F3"],
    ("kwin", "Switch to Desktop 4"): ["Ctrl+F4"],
    ("kwin", "Window to Desktop 1"): [],
    ("kwin", "Window to Desktop 2"): [],
    ("kwin", "Window to Desktop 3"): [],
    ("kwin", "Window to Desktop 4"): [],
    ("kwin", "view_zoom_in"): ["Meta++", "Meta+="],
    ("kwin", "view_zoom_out"): ["Meta+-"],
    ("kwin", "view_actual_size"): ["Meta+0"],
    # Session, audio, power, display
    ("ksmserver", "Lock Session"): ["Meta+L", "Screensaver"],
    ("ksmserver", "Log Out"): ["Ctrl+Alt+Del"],
    ("kmix", "increase_volume"): ["Volume Up"],
    ("kmix", "decrease_volume"): ["Volume Down"],
    ("kmix", "mute"): ["Volume Mute"],
    ("kmix", "mic_mute"): ["Microphone Mute", "Meta+Volume Mute"],
    ("org_kde_powerdevil", "Increase Screen Brightness"): ["Monitor Brightness Up"],
    ("org_kde_powerdevil", "Decrease Screen Brightness"): ["Monitor Brightness Down"],
    ("org_kde_powerdevil", "Toggle Keyboard Backlight"): ["Keyboard Light On/Off"],
    ("org_kde_powerdevil", "Increase Keyboard Brightness"): ["Keyboard Brightness Up"],
    ("org_kde_powerdevil", "Decrease Keyboard Brightness"): ["Keyboard Brightness Down"],
    ("org_kde_powerdevil", "PowerOff"): ["Power Off"],
    ("org_kde_powerdevil", "Sleep"): ["Sleep"],
    ("org_kde_powerdevil", "Hibernate"): ["Hibernate"],
    ("org_kde_powerdevil", "powerProfile"): ["Battery"],
    ("kscreen", "display"): ["Display", "Meta+P"],
}

# Plasma 6.7 component migration aliases (X-KDE-Migrate-Shortcut)
_COMPONENT_MIGRATION_ALIASES: dict[tuple[str, str], tuple[str, str, str]] = {
    ("kscreen", "display"): ("org.kde.kscreen.desktop", "ShowOSD", "service"),
}

# Map XKB grp:* options to equivalent Qt shortcut representations
_XKB_GRP_TO_QT: dict[str, set[str]] = {
    "grp:win_space_toggle": {"Meta+Space"},
    "grp:alt_shift_toggle": {"Alt+Shift", "Shift+Alt"},
    "grp:ctrl_shift_toggle": {"Ctrl+Shift", "Shift+Ctrl"},
    "grp:caps_toggle": {"CapsLock"},
    "grp:alt_space_toggle": {"Alt+Space"},
    "grp:ctrl_alt_toggle": {"Ctrl+Alt", "Alt+Ctrl"},
}

# Stock KDE Keyboard Layout Switcher shortcuts that do not constitute a user-added dual toggle
_STOCK_KWIN_LAYOUT_KEYS = frozenset({"Meta+Alt+K", "Ctrl+Alt+K"})

# Unmodified upstream KDE Plasma 6.7 stock punctuation bindings (non-shifted-digit) that ship in
# vanilla KDE packages and must not trigger false-positive SHORTCUTS_CYRILLIC_HYGIENE warnings.
_UPSTREAM_STOCK_PUNCTUATION_EXEMPTIONS: frozenset[tuple[str, str, str]] = frozenset(
    {
        ("org.kde.plasma.emojier.desktop", "_launch", "Meta+."),
        ("kwin", "view_zoom_in", "Meta++"),
        ("kwin", "view_zoom_in", "Meta+="),
        ("kwin", "view_zoom_out", "Meta+-"),
        ("kwin", "Walk Through Windows of Current Application", "Alt+`"),
        ("kwin", "Walk Through Windows of Current Application (Reverse)", "Alt+~"),
        ("kwin", "Walk Through Windows of Current Application", "Meta+`"),
        ("kwin", "Walk Through Windows of Current Application (Reverse)", "Meta+~"),
    }
)


@dataclass(slots=True)
class ActiveBindingRecord:
    component: str
    action: str
    kind: str  # "service" | "runtime"
    keys: list[str]
    default_keys: list[str]
    friendly_component: str = ""
    friendly_action: str = ""
    registered_in_dbus: bool = False


@dataclass(slots=True)
class KxkbAuditReport:
    path: str | None
    layouts: list[str]
    options: list[str]
    grp_options: list[str]
    cyrillic_present: bool
    us_first: bool
    dual_switcher: bool
    unsafe_bindings: list[dict[str, Any]]
    issues: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.issues) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "layouts": self.layouts,
            "options": self.options,
            "grp_options": self.grp_options,
            "cyrillic_present": self.cyrillic_present,
            "us_first": self.us_first,
            "dual_switcher": self.dual_switcher,
            "unsafe_bindings": self.unsafe_bindings,
            "ok": self.ok,
            "issues": self.issues,
        }


def check_preset_against_plasma67(preset: PresetSpec) -> list[dict[str, Any]]:
    """Verify a resolved preset causes 0 unintended collisions against stock KDE Plasma 6.7."""
    #Note: In stock Plasma 6.7, `KDE Keyboard Layout Switcher / Switch to Last-Used Keyboard Layout`
    # defaults to Meta+Alt+L ONLY as secondary unused when <=2 layouts or is shadowed; however let's
    # check all primary active Plasma 6.7 shortcuts not overridden by the preset.
    effective: dict[tuple[str, str], list[str]] = {
        pair: list(keys)
        for pair, keys in PLASMA_67_STOCK_SHORTCUTS.items()
        if pair != ("KDE Keyboard Layout Switcher", "Switch to Last-Used Keyboard Layout")
        and pair != ("plasmashell", "previous activity")
    }
    for b in preset.bindings:
        effective[(b.component, b.action)] = list(b.keys)

    owners_by_key: dict[str, list[tuple[str, str]]] = {}
    for pair, keys in effective.items():
        for k in keys:
            canon = canonicalize_seq(k)
            if canon:
                owners_by_key.setdefault(canon, []).append(pair)

    preset_pairs = {(b.component, b.action) for b in preset.bindings}
    collisions: list[dict[str, Any]] = []
    for key, pairs in sorted(owners_by_key.items()):
        if len(pairs) > 1 and any(p in preset_pairs for p in pairs):
            collisions.append(
                {
                    "key": key,
                    "actions": [{"component": c, "action": a} for c, a in pairs],
                }
            )
    return collisions


def _default_xdg_dir(env_name: str, rel_fallback: str) -> Path:
    val = os.environ.get(env_name, "").strip()
    return Path(val) if val else (Path.home() / rel_fallback)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ShortcutsEngine:
    """High-level coordinator across presets, user TOML, live D-Bus, KConfig, and backups."""

    def __init__(
        self,
        *,
        config_home: Path | None = None,
        data_home: Path | None = None,
        state_home: Path | None = None,
        xdg_data_dirs: str | Sequence[Path] | None = None,
        xdg_config_dirs: str | Sequence[Path] | None = None,
        presets_dir: Path | None = None,
        hardware_dir: Path | None = None,
        dbus_backend: DBusShortcutBackend | None = None,
        force_offline: bool = False,
        envd_path: Path = Path("/etc/env.d/90kensan-xdg"),
    ) -> None:
        self.config_home = config_home or _default_xdg_dir("XDG_CONFIG_HOME", ".config")
        self.data_home = data_home or _default_xdg_dir("XDG_DATA_HOME", ".local/share")
        self.state_home = state_home or _default_xdg_dir("XDG_STATE_HOME", ".local/state")
        self.envd_path = envd_path
        self._explicit_xdg_data_dirs = (
            xdg_data_dirs if isinstance(xdg_data_dirs, str) else None
        )
        self.data_dirs = resolve_xdg_data_dirs(xdg_data_dirs, envd_path=envd_path)
        self.config_dirs = self._resolve_config_dirs(xdg_config_dirs)
        self.presets_dir = presets_dir or default_presets_dir()
        self.hardware_dir = hardware_dir or self._default_hardware_dir()
        self.dbus = dbus_backend or DBusShortcutBackend()
        self.force_offline = force_offline

    @staticmethod
    def _default_hardware_dir() -> Path:
        if SYSTEM_HARDWARE_DIR.is_dir():
            return SYSTEM_HARDWARE_DIR
        repo_hw = Path(__file__).resolve().parents[3] / "kensan-hardware" / "files"
        return repo_hw if repo_hw.is_dir() else SYSTEM_HARDWARE_DIR

    def _resolve_config_dirs(self, explicit: str | Sequence[Path] | None) -> list[Path]:
        if explicit is not None:
            if isinstance(explicit, str):
                return [Path(p) for p in explicit.split(":") if p.strip()]
            return [Path(p) for p in explicit]
        raw = os.environ.get("XDG_CONFIG_DIRS", "") or read_envd_var(
            self.envd_path, "XDG_CONFIG_DIRS"
        )
        if not raw:
            raw = "/etc/xdg/kensan-override:/usr/share/kensan-defaults/xdg:/etc/xdg"
        return [Path(p) for p in raw.split(":") if p.strip()]

    @property
    def kglobalshortcutsrc_path(self) -> Path:
        return self.config_home / "kglobalshortcutsrc"

    @property
    def user_config_path(self) -> Path:
        return self.config_home / "kensan" / "shortcuts.toml"

    @property
    def backups_dir(self) -> Path:
        return self.state_home / "kensan" / "shortcuts" / "backups"

    def active_backend_name(self) -> str:
        if self.force_offline:
            return "offline-kconfig"
        return "dbus-wayland" if self.dbus.is_available() else "offline-kconfig"

    def read_active_registry(self) -> tuple[str, dict[tuple[str, str], ActiveBindingRecord]]:
        """Read current active shortcuts from live D-Bus (when available) or offline KConfig + `.desktop` cascade."""
        backend = self.active_backend_name()
        catalog = discover_desktop_catalog(data_home=self.data_home, data_dirs=self.data_dirs)
        upstream_catalog = discover_desktop_catalog(
            data_home=self.data_home,
            data_dirs=self.data_dirs,
            include_kensan_cascade=False,
        )

        if backend == "dbus-wayland":
            live = self.dbus.list_all_shortcuts()
            records: dict[tuple[str, str], ActiveBindingRecord] = {}
            for pair, info in live.items():
                def_keys = list(info.default_keys)
                if info.kind == "service" and not def_keys:
                    up_meta = upstream_catalog.get(info.component) or catalog.get(info.component)
                    if up_meta is not None:
                        def_keys = up_meta.action_shortcuts(info.action)
                records[pair] = ActiveBindingRecord(
                    component=info.component,
                    action=info.action,
                    kind=info.kind,
                    keys=list(info.keys),
                    default_keys=def_keys,
                    friendly_component=info.friendly_component,
                    friendly_action=info.friendly_action,
                    registered_in_dbus=True,
                )
            return backend, records

        # Offline KConfig mode: combine kglobalshortcutsrc with XDG_DATA_DIRS/kglobalaccel/*.desktop defaults
        kcfg = parse_kglobalshortcutsrc(self.kglobalshortcutsrc_path)
        records = {}
        for pair, entry in kcfg.items():
            def_keys = list(entry.default_keys)
            if entry.kind == "service" and not def_keys:
                up_meta = upstream_catalog.get(entry.component) or catalog.get(entry.component)
                if up_meta is not None:
                    def_keys = up_meta.action_shortcuts(entry.action)
                elif pair in PLASMA_67_STOCK_SHORTCUTS:
                    def_keys = list(PLASMA_67_STOCK_SHORTCUTS[pair])
            records[pair] = ActiveBindingRecord(
                component=entry.component,
                action=entry.action,
                kind=entry.kind,
                keys=list(entry.keys),
                default_keys=def_keys,
                friendly_component=entry.friendly_component,
                friendly_action=entry.friendly_name,
                registered_in_dbus=False,
            )

        # Overlay cascaded kglobalaccel/*.desktop defaults ONLY when user has no explicit entry in kglobalshortcutsrc
        if self.kglobalshortcutsrc_path.is_file():
            for desktop_id, meta in catalog.items():
                if not meta.is_kglobalaccel_dir:
                    continue
                up_meta = upstream_catalog.get(desktop_id) or meta
                if meta.shortcuts and (desktop_id, "_launch") not in records:
                    records[(desktop_id, "_launch")] = ActiveBindingRecord(
                        component=desktop_id,
                        action="_launch",
                        kind="service",
                        keys=list(meta.shortcuts),
                        default_keys=up_meta.action_shortcuts("_launch"),
                        friendly_component=meta.name,
                        friendly_action=meta.name,
                    )
                for act_id, act_meta in meta.actions.items():
                    if act_meta.shortcuts and (desktop_id, act_id) not in records:
                        records[(desktop_id, act_id)] = ActiveBindingRecord(
                            component=desktop_id,
                            action=act_id,
                            kind="service",
                            keys=list(act_meta.shortcuts),
                            default_keys=up_meta.action_shortcuts(act_id),
                            friendly_component=meta.name,
                            friendly_action=act_meta.name,
                        )

        return backend, records

    def find_conflicts(
        self,
        records: dict[tuple[str, str], ActiveBindingRecord],
    ) -> list[dict[str, Any]]:
        by_key: dict[str, list[dict[str, str]]] = {}
        for (comp, act), rec in sorted(records.items()):
            for k in rec.keys:
                try:
                    canon = canonicalize_seq(k)
                except KeySequenceError:
                    canon = k
                if canon:
                    by_key.setdefault(canon, []).append(
                        {"component": comp, "action": act, "kind": rec.kind}
                    )
        return [
            {"key": key, "actions": owners}
            for key, owners in sorted(by_key.items())
            if len(owners) > 1
        ]

    def audit_kxkbrc(
        self,
        records: dict[tuple[str, str], ActiveBindingRecord],
        *,
        force_cyrillic_check: bool = False,
    ) -> KxkbAuditReport:
        candidates = [self.config_home / "kxkbrc", *(d / "kxkbrc" for d in self.config_dirs)]
        chosen: Path | None = None
        for p in candidates:
            if p.is_file():
                chosen = p
                break

        layouts: list[str] = []
        options: list[str] = []
        if chosen is not None:
            section = ""
            for raw_ln in chosen.read_text(encoding="utf-8", errors="replace").splitlines():
                ln = raw_ln.strip()
                if not ln or ln.startswith("#"):
                    continue
                if ln.startswith("[") and ln.endswith("]"):
                    section = ln[1:-1].strip()
                    continue
                if section == "Layout" and "=" in ln:
                    k, v = ln.split("=", 1)
                    k = k.strip()
                    if "[$" in k:
                        k = k.split("[$", 1)[0].strip()
                    v = v.strip()
                    if k == "LayoutList" and not layouts:
                        layouts = [x.strip() for x in v.split(",") if x.strip()]
                    elif k == "Options" and not options:
                        options = [x.strip() for x in v.split(",") if x.strip()]

        grp_options = [opt for opt in options if opt.startswith("grp:")]
        cyrillic_present = any(l in ("ru", "ua") for l in layouts)
        us_first = (not layouts) or (layouts[0] == "us")

        kwin_layout_rec = records.get(
            ("KDE Keyboard Layout Switcher", "Switch to Next Keyboard Layout")
        )
        kwin_layout_keys = kwin_layout_rec.keys if kwin_layout_rec else []
        grp_equiv_keys: set[str] = set()
        for gopt in grp_options:
            grp_equiv_keys |= _XKB_GRP_TO_QT.get(gopt, set())

        # Dual switcher: grp:* in kxkbrc + non-stock KWin layout shortcut (e.g. Meta+Space) or overlapping combo
        non_stock_kwin_keys = [
            k for k in kwin_layout_keys if k not in _STOCK_KWIN_LAYOUT_KEYS
        ]
        overlapping_kwin_keys = [k for k in kwin_layout_keys if k in grp_equiv_keys]
        dual_switcher = bool(grp_options) and bool(non_stock_kwin_keys or overlapping_kwin_keys)

        unsafe_bindings: list[dict[str, Any]] = []
        if cyrillic_present or force_cyrillic_check:
            for (comp, act), rec in sorted(records.items()):
                for k in rec.keys:
                    if (comp, act, k) in _UPSTREAM_STOCK_PUNCTUATION_EXEMPTIONS:
                        continue
                    hazard = explain_cyrillic_hazard(k)
                    if hazard is not None:
                        unsafe_bindings.append(
                            {
                                "component": comp,
                                "action": act,
                                "key": k,
                                "reason": hazard,
                            }
                        )

        issues: list[str] = []
        if cyrillic_present and not us_first:
            issues.append(
                f"kxkbrc LayoutList={','.join(layouts)!r} must place 'us' first (index 0) for Wayland Latin shortcut fallback."
            )
        if dual_switcher:
            issues.append(
                f"Dual layout switcher active: kxkbrc Options has {grp_options} while KWin 'Switch to Next Keyboard Layout' binds {kwin_layout_keys}."
            )
        if cyrillic_present and unsafe_bindings:
            sample = ", ".join(
                f"{item['component']}/{item['action']} ({item['key']})"
                for item in unsafe_bindings[:5]
            )
            issues.append(
                f"{len(unsafe_bindings)} active shortcut(s) use punctuation or shifted digits unsafe in ru/ua layouts: {sample}"
            )

        return KxkbAuditReport(
            path=str(chosen) if chosen else None,
            layouts=layouts,
            options=options,
            grp_options=grp_options,
            cyrillic_present=cyrillic_present,
            us_first=us_first,
            dual_switcher=dual_switcher,
            unsafe_bindings=unsafe_bindings,
            issues=issues,
        )

    def load_hardware_capabilities(self) -> dict[str, Any] | None:
        if not self.hardware_dir.is_dir():
            return None
        for candidate in sorted(self.hardware_dir.rglob("shortcuts-capabilities.json")):
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except (OSError, json.JSONDecodeError):
                continue
        return None

    # --- Backup & Rollback ---

    def create_backup(
        self,
        *,
        reason: str,
        active_records: dict[tuple[str, str], ActiveBindingRecord] | None = None,
    ) -> tuple[str, Path]:
        """Snapshot `kglobalshortcutsrc`, `shortcuts.toml`, and active binding map; rotate to 20 backups."""
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc)
        base_id = now.strftime("%Y%m%dT%H%M%S.%fZ")
        backup_id = base_id
        seq = 1
        while (self.backups_dir / f"{backup_id}.manifest.json").exists():
            backup_id = f"{base_id}-{seq}"
            seq += 1

        kcfg_src = self.kglobalshortcutsrc_path
        kcfg_bak = self.backups_dir / f"kglobalshortcutsrc.{backup_id}.bak"
        kcfg_existed = kcfg_src.is_file()
        kcfg_sha: str | None = None
        if kcfg_existed:
            raw_bytes = kcfg_src.read_bytes()
            write_bytes_atomic(kcfg_bak, raw_bytes, mode=0o600)
            kcfg_sha = _sha256_bytes(raw_bytes)

        ucfg_src = self.user_config_path
        ucfg_bak = self.backups_dir / f"shortcuts.toml.{backup_id}.bak"
        ucfg_existed = ucfg_src.is_file()
        ucfg_sha: str | None = None
        if ucfg_existed:
            ubytes = ucfg_src.read_bytes()
            write_bytes_atomic(ucfg_bak, ubytes, mode=0o600)
            ucfg_sha = _sha256_bytes(ubytes)

        snapshot_entries: list[dict[str, Any]] = []
        if active_records is not None:
            for (comp, act), rec in sorted(active_records.items()):
                snapshot_entries.append(
                    {
                        "component": comp,
                        "action": act,
                        "kind": rec.kind,
                        "keys": list(rec.keys),
                        "friendly_component": rec.friendly_component,
                        "friendly_action": rec.friendly_action,
                    }
                )

        manifest = {
            "schema_version": SCHEMA_VERSION,
            "backup_id": backup_id,
            "created_at": now.isoformat(),
            "reason": reason,
            "kglobalshortcutsrc_path": str(kcfg_src),
            "kglobalshortcutsrc_backup": str(kcfg_bak) if kcfg_existed else None,
            "kglobalshortcutsrc_existed": kcfg_existed,
            "kglobalshortcutsrc_sha256": kcfg_sha,
            "shortcuts_toml_path": str(ucfg_src),
            "shortcuts_toml_backup": str(ucfg_bak) if ucfg_existed else None,
            "shortcuts_toml_existed": ucfg_existed,
            "shortcuts_toml_sha256": ucfg_sha,
            "active_snapshot": snapshot_entries,
        }
        manifest_path = self.backups_dir / f"{backup_id}.manifest.json"
        write_text_atomic(
            manifest_path,
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            mode=0o600,
        )
        self._prune_old_backups()
        return backup_id, kcfg_bak if kcfg_existed else manifest_path

    def _prune_old_backups(self) -> None:
        if not self.backups_dir.is_dir():
            return
        manifests = sorted(self.backups_dir.glob("*.manifest.json"))
        if len(manifests) <= MAX_BACKUPS:
            return
        for old_manifest in manifests[: len(manifests) - MAX_BACKUPS]:
            try:
                data = json.loads(old_manifest.read_text(encoding="utf-8"))
                for key in ("kglobalshortcutsrc_backup", "shortcuts_toml_backup"):
                    p_str = data.get(key)
                    if p_str:
                        Path(p_str).unlink(missing_ok=True)
            except (OSError, json.JSONDecodeError):
                pass
            old_manifest.unlink(missing_ok=True)

    def list_backups(self) -> list[dict[str, Any]]:
        if not self.backups_dir.is_dir():
            return []
        items: list[dict[str, Any]] = []
        for mf in sorted(self.backups_dir.glob("*.manifest.json"), reverse=True):
            try:
                data = json.loads(mf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            items.append(
                {
                    "backup_id": data.get("backup_id", mf.name.removesuffix(".manifest.json")),
                    "created_at": data.get("created_at"),
                    "reason": data.get("reason"),
                    "kglobalshortcutsrc_existed": data.get("kglobalshortcutsrc_existed", False),
                    "shortcuts_toml_existed": data.get("shortcuts_toml_existed", False),
                    "kglobalshortcutsrc_backup": data.get("kglobalshortcutsrc_backup"),
                    "manifest_path": str(mf),
                }
            )
        return items

    def rollback(
        self,
        *,
        backup_id: str | None = None,
        pretend: bool = False,
    ) -> dict[str, Any]:
        backups = self.list_backups()
        if not backups:
            raise FileNotFoundError(f"No shortcut backups found in '{self.backups_dir}'")
        if backup_id is None:
            chosen_meta = backups[0]
        else:
            matches = [b for b in backups if b["backup_id"] == backup_id]
            if not matches:
                raise FileNotFoundError(f"Backup ID '{backup_id}' not found in '{self.backups_dir}'")
            chosen_meta = matches[0]

        mf_path = Path(chosen_meta["manifest_path"])
        manifest = json.loads(mf_path.read_text(encoding="utf-8"))
        backend, current_records = self.read_active_registry()

        snap_map: dict[tuple[str, str], dict[str, Any]] = {
            (row["component"], row["action"]): row
            for row in manifest.get("active_snapshot", [])
        }
        dbus_sync_ops: list[dict[str, Any]] = []
        if snap_map:
            all_pairs = sorted(set(snap_map.keys()) | set(current_records.keys()))
            for pair in all_pairs:
                cur_keys = current_records[pair].keys if pair in current_records else []
                target_row = snap_map.get(pair)
                target_keys = list(target_row["keys"]) if target_row else []
                if set(cur_keys) != set(target_keys):
                    dbus_sync_ops.append(
                        {
                            "component": pair[0],
                            "action": pair[1],
                            "old_keys": cur_keys,
                            "new_keys": target_keys,
                            "friendly_component": (
                                target_row.get("friendly_component", "") if target_row else ""
                            ),
                            "friendly_action": (
                                target_row.get("friendly_action", "") if target_row else ""
                            ),
                        }
                    )

        if not pretend:
            # 1. Restore shortcuts.toml byte-for-byte
            if manifest.get("shortcuts_toml_existed") and manifest.get("shortcuts_toml_backup"):
                bak_toml = Path(manifest["shortcuts_toml_backup"])
                if bak_toml.is_file():
                    write_bytes_atomic(self.user_config_path, bak_toml.read_bytes(), mode=0o600)
            else:
                self.user_config_path.unlink(missing_ok=True)

            # 2. Restore kglobalshortcutsrc or sync via live D-Bus
            if backend == "dbus-wayland":
                # First unbind actions that gained keys after backup, then restore original keys
                vacating = [op for op in dbus_sync_ops if not op["new_keys"]]
                claiming = [op for op in dbus_sync_ops if op["new_keys"]]
                for op in (*vacating, *claiming):
                    pair = (op["component"], op["action"])
                    if pair in current_records:
                        self.dbus.set_foreign_shortcut_keys(
                            op["component"],
                            op["action"],
                            op["new_keys"],
                            friendly_component=op["friendly_component"],
                            friendly_action=op["friendly_action"],
                        )
                    elif op["new_keys"]:
                        self.dbus.register_and_set_shortcut_keys(
                            op["component"],
                            op["action"],
                            op["new_keys"],
                            friendly_component=op["friendly_component"],
                            friendly_action=op["friendly_action"],
                        )
            else:
                if manifest.get("kglobalshortcutsrc_existed") and manifest.get(
                    "kglobalshortcutsrc_backup"
                ):
                    bak_kcfg = Path(manifest["kglobalshortcutsrc_backup"])
                    write_bytes_atomic(
                        self.kglobalshortcutsrc_path, bak_kcfg.read_bytes(), mode=0o600
                    )
                else:
                    self.kglobalshortcutsrc_path.unlink(missing_ok=True)

        return {
            "schema_version": SCHEMA_VERSION,
            "command": "rollback",
            "ok": True,
            "pretend": pretend,
            "backend": backend,
            "restored_backup_id": manifest["backup_id"],
            "restored_kglobalshortcutsrc": bool(manifest.get("kglobalshortcutsrc_existed")),
            "restored_shortcuts_toml": bool(manifest.get("shortcuts_toml_existed")),
            "synced_actions": len(dbus_sync_ops),
            "changes": dbus_sync_ops,
        }

    # --- Declarative Apply ---

    def _resolve_target_bindings(
        self,
        *,
        preset_name: str | None,
        reset: bool,
    ) -> tuple[PresetSpec, UserConfigSpec | None, list[BindingSpec]]:
        user_cfg: UserConfigSpec | None = None
        if self.user_config_path.is_file():
            user_cfg = load_user_config(self.user_config_path)

        effective_preset_name = preset_name or (user_cfg.preset if user_cfg else "default")
        preset = load_preset(effective_preset_name, presets_dir=self.presets_dir)

        bindings = [
            BindingSpec(
                group=b.group,
                kind=b.kind,
                component=b.component,
                action=b.action,
                keys=list(b.keys),
                friendly_component=b.friendly_component,
                friendly_action=b.friendly_action,
                skip_if_kxkb_grp_set=b.skip_if_kxkb_grp_set,
            )
            for b in preset.bindings
        ]

        # Apply user overrides & custom commands unless --reset or explicit --preset override without user cfg
        if user_cfg is not None and not reset and (preset_name is None or preset_name == user_cfg.preset):
            idx_map = {(b.component, b.action): i for i, b in enumerate(bindings)}
            for ov in user_cfg.overrides:
                pair = (ov.component, ov.action)
                if pair in idx_map:
                    prev = bindings[idx_map[pair]]
                    bindings[idx_map[pair]] = BindingSpec(
                        group=ov.group if ov.group != "custom" else prev.group,
                        kind=ov.kind,
                        component=ov.component,
                        action=ov.action,
                        keys=list(ov.keys),
                        friendly_component=ov.friendly_component or prev.friendly_component,
                        friendly_action=ov.friendly_action or prev.friendly_action,
                        skip_if_kxkb_grp_set=False,
                    )
                else:
                    idx_map[pair] = len(bindings)
                    bindings.append(ov)

            for cmd in user_cfg.commands:
                cb = cmd.to_binding()
                pair = (cb.component, cb.action)
                if pair in idx_map:
                    bindings[idx_map[pair]] = cb
                else:
                    idx_map[pair] = len(bindings)
                    bindings.append(cb)

        return preset, user_cfg, bindings

    @staticmethod
    def _is_user_customized(rec: ActiveBindingRecord, target_pair: tuple[str, str]) -> bool:
        """Determine whether an existing binding was customized by the user away from stock defaults."""
        stock_candidates: list[set[str]] = []
        if rec.default_keys:
            stock_candidates.append(set(rec.default_keys))
        if target_pair in PLASMA_67_STOCK_SHORTCUTS:
            stock_candidates.append(set(PLASMA_67_STOCK_SHORTCUTS[target_pair]))
        if target_pair == ("org.kde.falkon.desktop", "_launch"):
            stock_candidates.append({"Meta+B"})

        cur_set = set(rec.keys)
        if not cur_set:
            # Empty current binding counts as user-disabled ONLY if the action had a non-empty stock default
            return any(bool(cand) for cand in stock_candidates)

        if not stock_candidates:
            # Unknown third-party or custom action with active keys -> treat as user custom
            return True

        return not any(cur_set == cand for cand in stock_candidates)

    def apply(
        self,
        *,
        preset_name: str | None = None,
        pretend: bool = False,
        merge_defaults: bool = False,
        reset: bool = False,
        force_steal: bool = False,
    ) -> dict[str, Any]:
        preset, user_cfg, target_bindings = self._resolve_target_bindings(
            preset_name=preset_name,
            reset=reset,
        )
        backend, records = self.read_active_registry()
        kxkb = self.audit_kxkbrc(records)
        has_kxkb_grp = bool(kxkb.grp_options)

        # Normalize Plasma 6.7 migrated service aliases (e.g. kscreen/display -> org.kde.kscreen.desktop/ShowOSD)
        resolved_bindings: list[BindingSpec] = []
        for b in target_bindings:
            pair = (b.component, b.action)
            alias = _COMPONENT_MIGRATION_ALIASES.get(pair)
            if alias is not None and pair not in records and (alias[0], alias[1]) in records:
                resolved_bindings.append(
                    BindingSpec(
                        group=b.group,
                        kind=alias[2],
                        component=alias[0],
                        action=alias[1],
                        keys=list(b.keys),
                        friendly_component=b.friendly_component,
                        friendly_action=b.friendly_action,
                        skip_if_kxkb_grp_set=b.skip_if_kxkb_grp_set,
                    )
                )
            else:
                resolved_bindings.append(b)

        # Pass 1: identify unchanged and skipped_user_custom items first so we know which keys are vacated
        decision_by_pair: dict[tuple[str, str], str] = {}
        for b in resolved_bindings:
            pair = (b.component, b.action)
            rec = records.get(pair)
            old_keys = list(rec.keys) if rec else []

            if set(old_keys) == set(b.keys):
                decision_by_pair[pair] = "unchanged"
                continue

            if (
                b.skip_if_kxkb_grp_set
                and preset.policy.respect_existing_kxkb_toggle
                and has_kxkb_grp
                and not reset
            ):
                decision_by_pair[pair] = "skip_kxkb"
                continue

            if merge_defaults and not reset and rec is not None and self._is_user_customized(rec, pair):
                decision_by_pair[pair] = "skip_user_custom"
                continue

            decision_by_pair[pair] = "candidate"

        # Compute post-apply key ownership map for all actions NOT mutating as 'candidate'
        occupied_keys: dict[str, tuple[str, str]] = {}
        candidate_pairs = {p for p, d in decision_by_pair.items() if d == "candidate"}
        for pair, rec in records.items():
            if pair in candidate_pairs:
                continue
            for k in rec.keys:
                occupied_keys[k] = pair

        summary = {
            "added": 0,
            "updated": 0,
            "unchanged": 0,
            "skipped_user_custom": 0,
            "conflicts": 0,
        }
        changes: list[dict[str, Any]] = []
        warnings: list[str] = []
        executable_specs: list[tuple[BindingSpec, list[str], str]] = []
        stolen_unbounds: dict[tuple[str, str], list[str]] = {}

        for b in resolved_bindings:
            pair = (b.component, b.action)
            rec = records.get(pair)
            old_keys = list(rec.keys) if rec else []
            dec = decision_by_pair[pair]

            if dec == "unchanged":
                summary["unchanged"] += 1
                for k in old_keys:
                    occupied_keys[k] = pair
                continue

            if dec in ("skip_kxkb", "skip_user_custom"):
                summary["skipped_user_custom"] += 1
                reason_msg = (
                    f"kxkbrc already sets {kxkb.grp_options}"
                    if dec == "skip_kxkb"
                    else "preserving existing user customization"
                )
                changes.append(
                    {
                        "component": b.component,
                        "action": b.action,
                        "kind": b.kind,
                        "op": "skip_user_custom",
                        "old_keys": old_keys,
                        "new_keys": list(b.keys),
                        "reason": reason_msg,
                    }
                )
                for k in old_keys:
                    occupied_keys[k] = pair
                continue

            # Check key collisions against occupied_keys:
            # - If occupied by an unmodified stock KDE binding (not user-customized), release that stock key cleanly.
            # - If occupied by a user-customized binding, report a conflict unless --force-steal is passed.
            user_colliding: list[tuple[str, tuple[str, str]]] = []
            stock_releasing: list[tuple[str, tuple[str, str]]] = []
            for k in b.keys:
                owner = occupied_keys.get(k)
                if owner is not None and owner != pair:
                    owner_rec = records.get(owner)
                    if owner_rec is not None and not self._is_user_customized(owner_rec, owner):
                        stock_releasing.append((k, owner))
                    else:
                        user_colliding.append((k, owner))

            if user_colliding and not force_steal:
                summary["conflicts"] += 1
                conflict_desc = ", ".join(f"{k} -> {oc}/{oa}" for k, (oc, oa) in user_colliding)
                warnings.append(
                    f"Conflict on {b.component}/{b.action}: {conflict_desc} (pass --force-steal to override)."
                )
                changes.append(
                    {
                        "component": b.component,
                        "action": b.action,
                        "kind": b.kind,
                        "op": "conflict",
                        "old_keys": old_keys,
                        "new_keys": list(b.keys),
                        "conflicts_with": [
                            {"key": k, "component": oc, "action": oa}
                            for k, (oc, oa) in user_colliding
                        ],
                    }
                )
                for k in old_keys:
                    occupied_keys[k] = pair
                continue

            for k, owner in (*stock_releasing, *(user_colliding if force_steal else [])):
                owner_rec = records.get(owner)
                if owner_rec is not None:
                    rem = [
                        ek
                        for ek in stolen_unbounds.get(owner, list(owner_rec.keys))
                        if ek != k
                    ]
                    stolen_unbounds[owner] = rem
                occupied_keys.pop(k, None)

            op = "add" if not old_keys and b.keys else "update"
            if op == "add":
                summary["added"] += 1
            else:
                summary["updated"] += 1

            for k in b.keys:
                occupied_keys[k] = pair

            changes.append(
                {
                    "component": b.component,
                    "action": b.action,
                    "kind": b.kind,
                    "op": op,
                    "old_keys": old_keys,
                    "new_keys": list(b.keys),
                }
            )
            executable_specs.append((b, old_keys, op))

        backup_path_str: str | None = None
        relogin_recommended = False

        if not pretend and (executable_specs or stolen_unbounds):
            _, bak_path = self.create_backup(
                reason=f"apply:{preset.name}",
                active_records=records,
            )
            backup_path_str = str(bak_path)

            # Materialize any custom commands from shortcuts.toml prior to D-Bus registration
            created_cmd_components: set[str] = set()
            if user_cfg is not None and not reset:
                for cmd in user_cfg.commands:
                    write_custom_command_desktop(
                        cmd_id=cmd.id,
                        name=cmd.name,
                        exec_cmd=cmd.exec,
                        data_home=self.data_home,
                    )
                    created_cmd_components.add(cmd.desktop_id)
                if created_cmd_components:
                    refresh_ksycoca()

            # Two-phase ordering: vacate keys needed by other targets first to prevent transient D-Bus clashes
            all_claimed_new = {k for b, _, _ in executable_specs for k in b.keys}
            phase1_specs: list[BindingSpec] = []
            phase2_specs: list[BindingSpec] = []
            for b, old_keys, _ in executable_specs:
                vacates_needed = any((ok not in b.keys and ok in all_claimed_new) for ok in old_keys)
                if not b.keys or vacates_needed:
                    phase1_specs.append(b)
                else:
                    phase2_specs.append(b)

            if backend == "dbus-wayland":
                # First clear any force-stolen keys from external owners
                for owner_pair, remaining_keys in stolen_unbounds.items():
                    orec = records[owner_pair]
                    self.dbus.set_foreign_shortcut_keys(
                        owner_pair[0],
                        owner_pair[1],
                        remaining_keys,
                        friendly_component=orec.friendly_component,
                        friendly_action=orec.friendly_action,
                    )

                for b in (*phase1_specs, *phase2_specs):
                    pair = (b.component, b.action)
                    rec = records.get(pair)
                    need_relogin, warn = self.dbus.apply_and_verify(
                        component=b.component,
                        action=b.action,
                        keys=b.keys,
                        already_registered=bool(rec and rec.registered_in_dbus),
                        friendly_component=b.resolved_friendly_component(),
                        friendly_action=b.resolved_friendly_action(),
                        is_new_desktop_command=(b.component in created_cmd_components),
                    )
                    if need_relogin:
                        relogin_recommended = True
                    if warn:
                        warnings.append(warn)
            else:
                kcfg_muts: list[KConfigMutation] = []
                for owner_pair, remaining_keys in stolen_unbounds.items():
                    orec = records[owner_pair]
                    kcfg_muts.append(
                        KConfigMutation(
                            component=owner_pair[0],
                            action=owner_pair[1],
                            kind=orec.kind,
                            keys=remaining_keys,
                            friendly_component=orec.friendly_component,
                            friendly_action=orec.friendly_action,
                        )
                    )
                for b in (*phase1_specs, *phase2_specs):
                    kcfg_muts.append(
                        KConfigMutation(
                            component=b.component,
                            action=b.action,
                            kind=b.kind,
                            keys=list(b.keys),
                            friendly_component=b.resolved_friendly_component(),
                            friendly_action=b.resolved_friendly_action(),
                        )
                    )
                apply_mutations_offline(self.kglobalshortcutsrc_path, kcfg_muts)

        return {
            "schema_version": SCHEMA_VERSION,
            "command": "apply",
            "ok": summary["conflicts"] == 0,
            "pretend": pretend,
            "backend": backend,
            "preset": preset.name,
            "backup_path": backup_path_str,
            "summary": summary,
            "changes": changes,
            "warnings": warnings,
            "relogin_recommended": relogin_recommended,
        }

    # --- Status & 6 Tamegi Invariants ---

    def status(self, *, check_cyrillic: bool = False) -> dict[str, Any]:
        backend, records = self.read_active_registry()
        catalog = discover_desktop_catalog(data_home=self.data_home, data_dirs=self.data_dirs)
        conflicts = self.find_conflicts(records)

        cascade_ok, cascade_dirs, cascade_msg = check_xdg_data_cascade(
            self._explicit_xdg_data_dirs,
            envd_path=self.envd_path,
        )
        service_actions = {
            pair: rec.keys for pair, rec in records.items() if rec.kind == "service" and rec.keys
        }
        perm_issues = audit_desktop_exec_perms(
            data_home=self.data_home,
            data_dirs=self.data_dirs,
            active_service_components={comp for comp, _ in service_actions},
        )
        fmt_issues = audit_services_format(self.kglobalshortcutsrc_path)
        ref_issues = audit_broken_desktop_refs(service_actions, catalog=catalog)
        kxkb = self.audit_kxkbrc(records, force_cyrillic_check=check_cyrillic)

        user_cfg: UserConfigSpec | None = None
        if self.user_config_path.is_file():
            try:
                user_cfg = load_user_config(self.user_config_path)
            except SchemaValidationError:
                user_cfg = None

        backups = self.list_backups()
        hw_caps = self.load_hardware_capabilities()

        invariants = {
            "SHORTCUTS_XDG_DATA_CASCADE": {
                "status": "pass" if cascade_ok else "fail",
                "message": cascade_msg,
                "details": cascade_dirs,
            },
            "SHORTCUTS_CONFLICTS": {
                "status": "pass" if not conflicts else "fail",
                "message": (
                    "0 shortcut key collisions in active registry"
                    if not conflicts
                    else f"{len(conflicts)} shortcut key collision(s) detected"
                ),
                "details": conflicts,
            },
            "SHORTCUTS_DESKTOP_EXEC_PERMS": {
                "status": "pass" if not perm_issues else "fail",
                "message": (
                    "All kglobalaccel and user .desktop files satisfy KIO ownership/exec rules"
                    if not perm_issues
                    else f"{len(perm_issues)} .desktop permission issue(s)"
                ),
                "details": perm_issues,
            },
            "SHORTCUTS_SERVICES_FORMAT": {
                "status": "pass" if not fmt_issues else "fail",
                "message": (
                    "All [services][*.desktop] entries use clean Plasma 6 bare sequences"
                    if not fmt_issues
                    else f"{len(fmt_issues)} corrupted Plasma 5 triplet(s) in [services][*]"
                ),
                "details": fmt_issues,
            },
            "SHORTCUTS_BROKEN_DESKTOP_REF": {
                "status": "pass" if not ref_issues else "fail",
                "message": (
                    "All active [services][*.desktop] bindings reference valid executables"
                    if not ref_issues
                    else f"{len(ref_issues)} broken .desktop service reference(s)"
                ),
                "details": ref_issues,
            },
            "SHORTCUTS_CYRILLIC_HYGIENE": {
                "status": "pass" if kxkb.ok else "fail",
                "message": (
                    "Cyrillic layout order (us-first), toggle hygiene, and shortcut keysyms clean"
                    if kxkb.ok
                    else f"{len(kxkb.issues)} Cyrillic/kxkbrc hygiene issue(s)"
                ),
                "details": kxkb.issues,
            },
        }

        all_pass = all(inv["status"] == "pass" for inv in invariants.values())
        components = {comp for comp, _ in records}
        active_bindings = sum(1 for rec in records.values() if rec.keys)

        return {
            "schema_version": SCHEMA_VERSION,
            "command": "status",
            "ok": all_pass,
            "backend": backend,
            "preset": user_cfg.preset if user_cfg else "default",
            "user_config_path": str(self.user_config_path),
            "user_config_exists": self.user_config_path.is_file(),
            "total_components": len(components),
            "total_actions": len(records),
            "active_bindings": active_bindings,
            "conflicts": conflicts,
            "xdg_data_cascade": {
                "ok": cascade_ok,
                "dirs": cascade_dirs,
                "message": cascade_msg,
            },
            "kxkb": kxkb.to_dict(),
            "invariants": invariants,
            "backups_count": len(backups),
            "latest_backup_id": backups[0]["backup_id"] if backups else None,
            "hardware_capabilities": hw_caps,
        }

    # --- Bind / Unbind / Preset / Export / Import ---

    def _load_or_init_user_config(self) -> UserConfigSpec:
        if self.user_config_path.is_file():
            return load_user_config(self.user_config_path)
        return UserConfigSpec(preset="default", source_path=self.user_config_path)

    def _save_user_config(self, cfg: UserConfigSpec) -> None:
        write_text_atomic(self.user_config_path, dump_toml(cfg.to_dict()), mode=0o600)

    def bind(
        self,
        *,
        raw_keys: Sequence[str],
        desktop_id: str | None = None,
        component: str | None = None,
        action: str | None = None,
        command_exec: str | None = None,
        command_name: str | None = None,
        command_id: str | None = None,
        pretend: bool = False,
        force: bool = False,
    ) -> dict[str, Any]:
        canon_keys: list[str] = []
        for k in raw_keys:
            for part in k.split(",") if ("," in k and not k.strip().endswith("+,")) else [k]:
                c = canonicalize_seq(part)
                if c and c not in canon_keys:
                    canon_keys.append(c)
        if not canon_keys:
            raise ValueError("bind requires at least one non-empty key sequence")

        for k in canon_keys:
            hazard = explain_cyrillic_hazard(k)
            if hazard is not None and not force:
                raise ValueError(f"Cyrillic-unsafe shortcut '{k}': {hazard} (pass --force to override)")

        is_custom_cmd = command_exec is not None
        cmd_spec: CommandSpec | None = None
        if is_custom_cmd:
            if not command_name:
                raise ValueError("--command requires --name TITLE")
            slug = slugify_command_id(command_id or command_name)
            cmd_spec = CommandSpec(
                id=slug,
                name=command_name.strip(),
                exec=command_exec.strip(),
                keys=canon_keys,
            )
            target_component = cmd_spec.desktop_id
            target_action = "_launch"
            target_kind = "service"
            friendly_comp = cmd_spec.name
            friendly_act = cmd_spec.name
        elif desktop_id is not None:
            target_component = (
                desktop_id if desktop_id.endswith(".desktop") else f"{desktop_id}.desktop"
            )
            target_action = action or "_launch"
            target_kind = "service"
            friendly_comp = target_component[: -len(".desktop")].rsplit(".", 1)[-1]
            friendly_act = friendly_comp if target_action == "_launch" else target_action
        elif component is not None and action is not None:
            target_component = component
            target_action = action
            target_kind = "service" if component.endswith(".desktop") else "runtime"
            friendly_comp = component
            friendly_act = action
        else:
            raise ValueError(
                "bind requires (--desktop ID | --component COMP --action ACT | --command CMD --name TITLE)"
            )

        backend, records = self.read_active_registry()
        target_pair = (target_component, target_action)

        collisions: list[dict[str, str]] = []
        for pair, rec in records.items():
            if pair == target_pair:
                continue
            for k in canon_keys:
                if k in rec.keys:
                    collisions.append({"key": k, "component": pair[0], "action": pair[1]})

        if collisions and not force:
            desc = ", ".join(f"{c['key']} -> {c['component']}/{c['action']}" for c in collisions)
            raise ValueError(f"Key collision detected: {desc} (pass --force to steal)")

        backup_path_str: str | None = None
        desktop_file_path: str | None = None
        relogin_recommended = False
        warnings: list[str] = []

        if not pretend:
            _, bak = self.create_backup(
                reason=f"bind:{target_component}/{target_action}",
                active_records=records,
            )
            backup_path_str = str(bak)

            if cmd_spec is not None:
                dpath = write_custom_command_desktop(
                    cmd_id=cmd_spec.id,
                    name=cmd_spec.name,
                    exec_cmd=cmd_spec.exec,
                    data_home=self.data_home,
                )
                desktop_file_path = str(dpath)
                refresh_ksycoca()

            if backend == "dbus-wayland":
                for col in collisions:
                    orec = records[(col["component"], col["action"])]
                    rem = [ek for ek in orec.keys if ek != col["key"]]
                    self.dbus.set_foreign_shortcut_keys(
                        col["component"],
                        col["action"],
                        rem,
                        friendly_component=orec.friendly_component,
                        friendly_action=orec.friendly_action,
                    )
                existing_rec = records.get(target_pair)
                relogin_recommended, warn = self.dbus.apply_and_verify(
                    component=target_component,
                    action=target_action,
                    keys=canon_keys,
                    already_registered=bool(existing_rec and existing_rec.registered_in_dbus),
                    friendly_component=friendly_comp,
                    friendly_action=friendly_act,
                    is_new_desktop_command=is_custom_cmd,
                )
                if warn:
                    warnings.append(warn)
            else:
                muts: list[KConfigMutation] = []
                for col in collisions:
                    orec = records[(col["component"], col["action"])]
                    rem = [ek for ek in orec.keys if ek != col["key"]]
                    muts.append(
                        KConfigMutation(
                            component=col["component"],
                            action=col["action"],
                            kind=orec.kind,
                            keys=rem,
                            friendly_component=orec.friendly_component,
                            friendly_action=orec.friendly_action,
                        )
                    )
                muts.append(
                    KConfigMutation(
                        component=target_component,
                        action=target_action,
                        kind=target_kind,
                        keys=canon_keys,
                        friendly_component=friendly_comp,
                        friendly_action=friendly_act,
                    )
                )
                apply_mutations_offline(self.kglobalshortcutsrc_path, muts)

            # Persist in shortcuts.toml
            ucfg = self._load_or_init_user_config()
            if cmd_spec is not None:
                ucfg.commands = [c for c in ucfg.commands if c.id != cmd_spec.id] + [cmd_spec]
            else:
                ov = BindingSpec(
                    group="custom",
                    kind=target_kind,
                    component=target_component,
                    action=target_action,
                    keys=canon_keys,
                    friendly_component=friendly_comp,
                    friendly_action=friendly_act,
                )
                ucfg.overrides = [
                    o for o in ucfg.overrides if (o.component, o.action) != target_pair
                ] + [ov]
            self._save_user_config(ucfg)

        return {
            "schema_version": SCHEMA_VERSION,
            "command": "bind",
            "ok": True,
            "pretend": pretend,
            "backend": backend,
            "component": target_component,
            "action": target_action,
            "kind": target_kind,
            "keys": canon_keys,
            "desktop_file": desktop_file_path,
            "backup_path": backup_path_str,
            "warnings": warnings,
            "relogin_recommended": relogin_recommended,
        }

    def unbind(
        self,
        *,
        key_seq: str | None = None,
        component: str | None = None,
        action: str | None = None,
        remove_command: bool = False,
        pretend: bool = False,
    ) -> dict[str, Any]:
        backend, records = self.read_active_registry()
        target_pair: tuple[str, str] | None = None
        new_keys: list[str] = []

        if component is not None and action is not None:
            target_pair = (component, action)
            new_keys = []
        elif key_seq is not None:
            canon = canonicalize_seq(key_seq)
            for pair, rec in records.items():
                if canon in rec.keys:
                    target_pair = pair
                    new_keys = [k for k in rec.keys if k != canon]
                    break
            if target_pair is None and self.user_config_path.is_file():
                ucfg_probe = load_user_config(self.user_config_path)
                for cmd in ucfg_probe.commands:
                    if canon in cmd.keys:
                        target_pair = (cmd.desktop_id, "_launch")
                        new_keys = [k for k in cmd.keys if k != canon]
                        break
            if target_pair is None:
                raise ValueError(f"No active shortcut found for key '{canon}'")
        else:
            raise ValueError("unbind requires (--keys SEQ | --component COMP --action ACT)")

        if remove_command:
            new_keys = []

        rec = records.get(target_pair)
        old_keys = list(rec.keys) if rec else []
        target_kind = (
            rec.kind
            if rec is not None
            else ("service" if target_pair[0].endswith(".desktop") else "runtime")
        )
        backup_path_str: str | None = None
        removed_desktop = False

        if not pretend:
            _, bak = self.create_backup(
                reason=f"unbind:{target_pair[0]}/{target_pair[1]}",
                active_records=records,
            )
            backup_path_str = str(bak)

            if backend == "dbus-wayland":
                self.dbus.set_foreign_shortcut_keys(
                    target_pair[0],
                    target_pair[1],
                    new_keys,
                    friendly_component=rec.friendly_component if rec else target_pair[0],
                    friendly_action=rec.friendly_action if rec else target_pair[1],
                )
            else:
                apply_mutations_offline(
                    self.kglobalshortcutsrc_path,
                    [
                        KConfigMutation(
                            component=target_pair[0],
                            action=target_pair[1],
                            kind=target_kind,
                            keys=new_keys,
                            friendly_component=rec.friendly_component if rec else target_pair[0],
                            friendly_action=rec.friendly_action if rec else target_pair[1],
                        )
                    ],
                )

            if remove_command and target_pair[0].startswith("kensan-cmd-"):
                removed_desktop = remove_custom_command_desktop(
                    target_pair[0], data_home=self.data_home
                )
                if removed_desktop:
                    refresh_ksycoca()

            if self.user_config_path.is_file():
                ucfg = load_user_config(self.user_config_path)
                if target_pair[0].startswith("kensan-cmd-"):
                    if remove_command or not new_keys:
                        ucfg.commands = [
                            c for c in ucfg.commands if c.desktop_id != target_pair[0]
                        ]
                    else:
                        for c in ucfg.commands:
                            if c.desktop_id == target_pair[0]:
                                c.keys = new_keys
                else:
                    ucfg.overrides = [
                        o for o in ucfg.overrides if (o.component, o.action) != target_pair
                    ] + [
                        BindingSpec(
                            group="custom",
                            kind=target_kind,
                            component=target_pair[0],
                            action=target_pair[1],
                            keys=new_keys,
                        )
                    ]
                self._save_user_config(ucfg)

        return {
            "schema_version": SCHEMA_VERSION,
            "command": "unbind",
            "ok": True,
            "pretend": pretend,
            "backend": backend,
            "component": target_pair[0],
            "action": target_pair[1],
            "old_keys": old_keys,
            "new_keys": new_keys,
            "removed_command_desktop": removed_desktop,
            "backup_path": backup_path_str,
        }

    def use_preset(
        self,
        name: str,
        *,
        apply_now: bool = False,
        pretend: bool = False,
        reset: bool = False,
        merge_defaults: bool = False,
        force_steal: bool = False,
    ) -> dict[str, Any]:
        preset = load_preset(name, presets_dir=self.presets_dir)
        ucfg = self._load_or_init_user_config()
        ucfg.preset = preset.name
        if reset:
            ucfg.overrides = []

        if not pretend:
            if not apply_now:
                _, records = self.read_active_registry()
                self.create_backup(reason=f"preset:use:{preset.name}", active_records=records)
            self._save_user_config(ucfg)

        if apply_now:
            return self.apply(
                preset_name=preset.name,
                pretend=pretend,
                merge_defaults=merge_defaults,
                reset=reset,
                force_steal=force_steal,
            )

        return {
            "schema_version": SCHEMA_VERSION,
            "command": "preset",
            "subcommand": "use",
            "ok": True,
            "pretend": pretend,
            "preset": preset.name,
            "user_config_path": str(self.user_config_path),
            "applied": False,
        }

    def export_toml(self, *, include_all: bool = False) -> tuple[str, dict[str, Any]]:
        ucfg = self._load_or_init_user_config()
        if not include_all:
            payload = ucfg.to_dict()
            return dump_toml(payload), payload

        _, records = self.read_active_registry()
        preset = load_preset(ucfg.preset, presets_dir=self.presets_dir)
        preset_map = {(b.component, b.action): set(b.keys) for b in preset.bindings}
        cmd_desktops = {c.desktop_id for c in ucfg.commands}

        overrides: list[dict[str, Any]] = []
        for (comp, act), rec in sorted(records.items()):
            if comp in cmd_desktops:
                continue
            if not rec.keys and (comp, act) not in preset_map:
                continue
            if (comp, act) in preset_map and set(rec.keys) == preset_map[(comp, act)]:
                continue
            overrides.append(
                {
                    "kind": rec.kind,
                    "component": comp,
                    "action": act,
                    "keys": list(rec.keys),
                }
            )

        payload = {
            "schema_version": SCHEMA_VERSION,
            "preset": ucfg.preset,
            "overrides": overrides,
            "commands": [c.to_dict() for c in ucfg.commands],
        }
        return dump_toml(payload), payload

    def import_toml(
        self,
        source_file: Path,
        *,
        pretend: bool = False,
        replace: bool = False,
        force_steal: bool = False,
    ) -> dict[str, Any]:
        imported = load_user_config(source_file, enforce_cyrillic=True)
        # Validate referenced preset exists
        load_preset(imported.preset, presets_dir=self.presets_dir)

        catalog = discover_desktop_catalog(data_home=self.data_home, data_dirs=self.data_dirs)
        cmd_ids = {c.desktop_id for c in imported.commands}
        warnings: list[str] = []
        valid_overrides: list[BindingSpec] = []
        for ov in imported.overrides:
            if ov.kind == "service" and ov.component not in catalog and ov.component not in cmd_ids:
                warnings.append(
                    f"Skipping override for missing .desktop service '{ov.component}' on target host."
                )
                continue
            valid_overrides.append(ov)
        imported.overrides = valid_overrides

        if replace or not self.user_config_path.is_file():
            merged_cfg = imported
        else:
            cur = load_user_config(self.user_config_path)
            cur.preset = imported.preset
            ov_map = {(o.component, o.action): o for o in cur.overrides}
            for o in imported.overrides:
                ov_map[(o.component, o.action)] = o
            cur.overrides = list(ov_map.values())

            cmd_map = {c.id: c for c in cur.commands}
            for c in imported.commands:
                cmd_map[c.id] = c
            cur.commands = list(cmd_map.values())
            merged_cfg = cur

        if not pretend:
            self._save_user_config(merged_cfg)
            res = self.apply(
                preset_name=merged_cfg.preset,
                pretend=False,
                merge_defaults=not replace,
                reset=False,
                force_steal=force_steal,
            )
        else:
            # Preview against merged configuration without writing shortcuts.toml
            old_cfg_exists = self.user_config_path.is_file()
            res = {
                "schema_version": SCHEMA_VERSION,
                "command": "import",
                "ok": True,
                "pretend": True,
                "preset": merged_cfg.preset,
                "imported_overrides": len(imported.overrides),
                "imported_commands": len(imported.commands),
                "mode": "replace" if replace or not old_cfg_exists else "merge",
                "warnings": warnings,
            }
            return res

        res["command"] = "import"
        res["warnings"] = warnings + res.get("warnings", [])
        return res

    def list_presets_info(self) -> list[PresetSpec]:
        return list_presets(presets_dir=self.presets_dir)


def apply_preset(
    *,
    preset_name: str = "default",
    pretend: bool = False,
    merge_defaults: bool = True,
    reset: bool = False,
    force_steal: bool = False,
    offline: bool = False,
) -> dict[str, Any]:
    """Top-level helper invoked by `kensan-shortcuts-migrate.py` (`kconf_update` Version=6)."""
    engine = ShortcutsEngine(force_offline=offline)
    return engine.apply(
        preset_name=preset_name,
        pretend=pretend,
        merge_defaults=merge_defaults,
        reset=reset,
        force_steal=force_steal,
    )
