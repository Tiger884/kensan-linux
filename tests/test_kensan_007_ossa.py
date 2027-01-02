"""Unit tests for Kensan Linux 0.0.7 Ossa Design System (Ossa Alba & Ossa Nigra)."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestKensan007OssaDesignSystem(unittest.TestCase):
    def test_tokens_json_completeness_and_portal_tuples(self) -> None:
        tokens_path = ROOT / "overlay/app-kensan/kensan-plasma-theme/files/tokens.json"
        data = json.loads(tokens_path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], "0.0.7")
        self.assertEqual(data["system"], "Ossa")
        self.assertEqual(set(data["rendering_profiles"].keys()), {"eco", "balanced", "ultra"})

        alba = data["themes"]["ossa-alba"]
        nigra = data["themes"]["ossa-nigra"]
        # 30 UI tokens in Ossa Alba + 32 UI tokens in Ossa Nigra = 62 UI tokens
        self.assertEqual(len(alba["ui"]), 30)
        self.assertEqual(len(nigra["ui"]), 32)
        # 16 ANSI slots each = 32 ANSI-16 slots
        self.assertEqual(len(alba["ansi16"]), 16)
        self.assertEqual(len(nigra["ansi16"]), 16)

        self.assertEqual(alba["portal"]["color_scheme"], 2)
        self.assertEqual(alba["portal"]["accent_color_srgb"], [0.6784, 0.3255, 0.1020])
        self.assertEqual(nigra["portal"]["color_scheme"], 1)
        self.assertEqual(nigra["portal"]["accent_color_srgb"], [0.3490, 0.7490, 0.7451])

    def test_plasma_kvantum_gtk4_hyprland_shader_and_terminals(self) -> None:
        theme_root = ROOT / "overlay/app-kensan/kensan-plasma-theme/files"
        self.assertIn("AccentColor=173,83,26", (theme_root / "OssaAlba.colors").read_text(encoding="utf-8"))
        self.assertIn("AccentColor=89,191,190", (theme_root / "OssaNigra.colors").read_text(encoding="utf-8"))

        for fname in (
            "OssaAlba.colorscheme",
            "OssaNigra.colorscheme",
            "OssaAlba.profile",
            "OssaNigra.profile",
            "OssaAlba.kvconfig",
            "OssaNigra.kvconfig",
            "ossa-alba-gtk4.css",
            "ossa-nigra-gtk4.css",
            "hyprland-ossa-alba.conf",
            "hyprland-ossa-nigra.conf",
            "oil_sheen.frag",
            "ghostty-ossa-alba",
            "ghostty-ossa-nigra",
            "foot-ossa-alba.ini",
            "foot-ossa-nigra.ini",
        ):
            self.assertTrue((theme_root / fname).is_file(), f"Missing {fname}")

        for lnf in ("ossa-alba", "ossa-nigra"):
            meta = json.loads((theme_root / lnf / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["KPlugin"]["Version"], "0.0.7")

    def test_wallpapers_boot_chrome_and_profile_007(self) -> None:
        art_root = ROOT / "overlay/app-kensan/kensan-artwork/files"
        for wp in ("wallpaper-ossa-alba", "wallpaper-ossa-nigra"):
            self.assertTrue((art_root / f"{wp}-3840x2160.svg").is_file())
            self.assertTrue((art_root / f"{wp}-metadata.json").is_file())

        grub_txt = (ROOT / "overlay/app-kensan/kensan-grub-theme/files/theme-0.0.7.txt").read_text(encoding="utf-8")
        self.assertIn("#151210", grub_txt)
        self.assertIn("0.0.7", grub_txt)

        chrome_html = (ROOT / "overlay/app-kensan/kensan-chrome-branding/files/index-0.0.7.html").read_text(encoding="utf-8")
        self.assertIn("#F7F4ED", chrome_html)
        self.assertIn("#151210", chrome_html)

        prof_defaults = (ROOT / "overlay/profiles/binsui/0.0.7/make.defaults").read_text(encoding="utf-8")
        self.assertIn('BRANDING_OS_VERSION_ID="0.0.7"', prof_defaults)
        profiles_desc = (ROOT / "overlay/profiles/profiles.desc").read_text(encoding="utf-8")
        self.assertIn("binsui/0.0.7", profiles_desc)

        for ebuild in (
            "overlay/app-kensan/kensan/kensan-0.0.7.ebuild",
            "overlay/app-kensan/kensan-artwork/kensan-artwork-0.0.7.ebuild",
            "overlay/app-kensan/kensan-chrome-branding/kensan-chrome-branding-0.0.7.ebuild",
            "overlay/app-kensan/kensan-desktop-defaults/kensan-desktop-defaults-0.0.7.ebuild",
            "overlay/app-kensan/kensan-desktop-meta/kensan-desktop-meta-0.0.7.ebuild",
            "overlay/app-kensan/kensan-grub-theme/kensan-grub-theme-0.0.7.ebuild",
            "overlay/app-kensan/kensan-meta/kensan-meta-0.0.7.ebuild",
            "overlay/app-kensan/kensan-plasma-theme/kensan-plasma-theme-0.0.7.ebuild",
            "overlay/app-kensan/kensan-plymouth-theme/kensan-plymouth-theme-0.0.7.ebuild",
            "overlay/app-kensan/kensan-sddm-theme/kensan-sddm-theme-0.0.7.ebuild",
        ):
            self.assertTrue((ROOT / ebuild).is_file(), f"Missing ebuild {ebuild}")


if __name__ == "__main__":
    unittest.main()
