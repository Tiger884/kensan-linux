"""Unit tests for Kensan Linux 0.0.6 dual themes (Ivory Bone / Charred Bone) and Chrome branding."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/app-kensan/kensan-lib/files"))


def _load_kensan_cli():
    loader = importlib.machinery.SourceFileLoader(
        "kensan_cli_006",
        str(ROOT / "overlay/app-kensan/kensan/files/kensan"),
    )
    spec = importlib.util.spec_from_loader("kensan_cli_006", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class TestKensan006ThemesAndChromeBranding(unittest.TestCase):
    def test_chrome_policy_and_desktop_files_valid(self) -> None:
        policy_path = ROOT / "overlay/app-kensan/kensan-chrome-branding/files/kensan-browser.json"
        data = json.loads(policy_path.read_text(encoding="utf-8"))
        self.assertEqual(data["HomepageLocation"], "file:///usr/share/kensan/chrome/startpage/index.html")
        self.assertFalse(data["MetricsReportingEnabled"])

        desktop_text = (
            ROOT / "overlay/app-kensan/kensan-chrome-branding/files/google-chrome.desktop"
        ).read_text(encoding="utf-8")
        self.assertIn("Icon=kensan-browser", desktop_text)
        self.assertIn("X-KDE-Shortcuts=Meta+B", desktop_text)
        self.assertIn("--ozone-platform-hint=auto", desktop_text)

    def test_both_plasma_themes_and_wallpapers_present(self) -> None:
        theme_root = ROOT / "overlay/app-kensan/kensan-plasma-theme/files"
        for scheme, accent in (
            ("KensanIvoryBone.colors", "AccentColor=200,122,25"),
            ("KensanCharredBone.colors", "AccentColor=46,125,130"),
        ):
            txt = (theme_root / scheme).read_text(encoding="utf-8")
            self.assertIn(accent, txt)

        for lnf in ("ivory-bone", "charred-bone"):
            meta = json.loads((theme_root / lnf / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["KPackageStructure"], "Plasma/LookAndFeel")
            layout_js = (theme_root / lnf / "org.kde.plasma.desktop-layout.js").read_text(encoding="utf-8")
            self.assertIn("applications:google-chrome.desktop", layout_js)

        art_root = ROOT / "overlay/app-kensan/kensan-artwork/files"
        for wp in ("wallpaper-ivory-bone", "wallpaper-charred-bone"):
            self.assertTrue((art_root / f"{wp}-3840x2160.svg").is_file())
            meta = json.loads((art_root / f"{wp}-metadata.json").read_text(encoding="utf-8"))
            self.assertIn("KPlugin", meta)

    def test_kensan_theme_cli_list_status_pretend_and_toggle(self) -> None:
        kensan_mod = _load_kensan_cli()
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td)
            (cfg / "kdeglobals").write_text(
                "[General]\nColorScheme=KensanIvoryBone\n[KDE]\nLookAndFeelPackage=org.kensanlinux.ivory-bone.desktop\n[Icons]\nTheme=breeze\n",
                encoding="utf-8",
            )
            old_xdg = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = str(cfg)
            try:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = kensan_mod.main(["theme", "list", "--json"])
                self.assertEqual(rc, 0)
                lst = json.loads(buf.getvalue())
                self.assertEqual({t["id"] for t in lst["themes"]}, {"ossa-alba", "ossa-nigra"})

                buf2 = io.StringIO()
                with redirect_stdout(buf2):
                    rc2 = kensan_mod.main(["theme", "status", "--json"])
                self.assertEqual(rc2, 0)
                st = json.loads(buf2.getvalue())
                self.assertEqual(st["active_theme"], "ossa-alba")

                # Toggle from ossa-alba (legacy KensanIvoryBone) -> ossa-nigra in --pretend mode
                buf3 = io.StringIO()
                with redirect_stdout(buf3):
                    rc3 = kensan_mod.main(["theme", "toggle", "--pretend", "--json"])
                self.assertEqual(rc3, 0)
                tog = json.loads(buf3.getvalue())
                self.assertTrue(tog["pretend"])
                self.assertEqual(tog["theme"]["id"], "ossa-nigra")
                self.assertEqual(tog["theme"]["color_scheme"], "OssaNigra")
            finally:
                if old_xdg is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = old_xdg


if __name__ == "__main__":
    unittest.main()
