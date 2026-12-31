#!/usr/bin/env python3
"""One-shot non-destructive Kensan 0.0.5 shortcuts migration invoked by kf6 kconf_update."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def _xdg_dir(env_var: str, fallback_rel: str) -> Path:
    val = os.environ.get(env_var)
    return Path(val) if val else Path.home() / fallback_rel


def main() -> int:
    # Respect explicit user opt-out / existing declarative configuration
    user_cfg = _xdg_dir("XDG_CONFIG_HOME", ".config") / "kensan" / "shortcuts.toml"
    if user_cfg.exists():
        return 0

    try:
        from kensan_shortcuts.engine import apply_preset
    except Exception as exc:
        print(f"kensan-shortcuts-migrate: import skipped: {exc}", file=sys.stderr)
        return 0

    # Strictly additive merge of default preset:
    # - creates timestamped backup first
    # - never overwrites existing user-customized shortcuts
    # - skips any binding whose key sequence is already claimed by another action
    # - preserves existing kxkbrc grp:* layout switchers
    # - uses D-Bus if kwin_wayland is already running, offline fallback otherwise
    result = apply_preset(
        preset_name="default",
        pretend=False,
        merge_defaults=True,
        reset=False,
        force_steal=False,
    )

    log_dir = _xdg_dir("XDG_STATE_HOME", ".local/state") / "kensan" / "shortcuts"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "migration_id": "kensan-0.0.5-shortcuts-additive-init",
        "result": result,
    }
    (log_dir / "migration-0.0.5.json").write_text(
        json.dumps(log_entry, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
