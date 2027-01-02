#!/usr/bin/env python3
"""Generate KDE Plasma 6, Konsole, Ghostty, and Foot themes from Ossa tokens.json."""

from __future__ import annotations

import json
from pathlib import Path


def hex_to_rgb(h: str) -> str:
    h = h.lstrip("#")
    return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)}"


def build_kde_colors(theme_id: str, data: dict) -> str:
    ui = data["ui"]
    is_light = data["mode"] == "light"
    name = data["name"]

    if is_light:
        bg_win = hex_to_rgb(ui["bg.canvas"]["hex"])
        bg_sunken = hex_to_rgb(ui["bg.surface.sunken"]["hex"])
        bg_elev1 = hex_to_rgb(ui["bg.surface.elev1"]["hex"])
        bg_elev2 = hex_to_rgb(ui["bg.surface.elev2"]["hex"])
        bg_backdrop = hex_to_rgb(ui["bg.header.backdrop"]["hex"])
        fg_pri = hex_to_rgb(ui["fg.primary"]["hex"])
        fg_sec = hex_to_rgb(ui["fg.secondary"]["hex"])
        fg_muted = hex_to_rgb(ui["fg.muted"]["hex"])
        fg_on_accent = hex_to_rgb(ui["fg.on_amber"]["hex"])
        accent = hex_to_rgb(ui["amber.cognac"]["hex"])
        hover = hex_to_rgb(ui["amber.core"]["hex"])
        link = hex_to_rgb(ui["amber.text_link"]["hex"])
        visited = hex_to_rgb(ui["amber.cherry"]["hex"])
        sel_alt = hex_to_rgb(ui["amber.cherry"]["hex"])
        pos = hex_to_rgb(ui["status.success.txt"]["hex"])
        neu = hex_to_rgb(ui["status.warning.txt"]["hex"])
        neg = hex_to_rgb(ui["status.error.txt"]["hex"])
        scheme_id = "OssaAlba"
    else:
        bg_win = hex_to_rgb(ui["bg.canvas"]["hex"])
        bg_sunken = hex_to_rgb(ui["bg.void"]["hex"])
        bg_elev1 = hex_to_rgb(ui["bg.surface.elev1"]["hex"])
        bg_elev2 = hex_to_rgb(ui["bg.surface.elev2"]["hex"])
        bg_backdrop = hex_to_rgb(ui["bg.header.backdrop"]["hex"])
        fg_pri = hex_to_rgb(ui["fg.primary"]["hex"])
        fg_sec = hex_to_rgb(ui["fg.secondary"]["hex"])
        fg_muted = hex_to_rgb(ui["fg.muted"]["hex"])
        fg_on_accent = hex_to_rgb(ui["fg.on_oil_dark"]["hex"])
        accent = hex_to_rgb(ui["oil.irid_teal"]["hex"])
        hover = hex_to_rgb(ui["oil.accent_hover"]["hex"])
        link = hex_to_rgb(ui["oil.text_link"]["hex"])
        visited = hex_to_rgb(ui["oil.irid_plum"]["hex"])
        sel_alt = hex_to_rgb(ui["oil.metallic"]["hex"])
        pos = hex_to_rgb(ui["status.success.txt"]["hex"])
        neu = hex_to_rgb(ui["status.warning.txt"]["hex"])
        neg = hex_to_rgb(ui["status.error.txt"]["hex"])
        scheme_id = "OssaNigra"

    sel_bg = hex_to_rgb(ui["amber.cognac"]["hex"] if is_light else ui["oil.accent_fill"]["hex"])

    return f"""[ColorEffects:Disabled]
Color={bg_sunken}
ColorAmount=0.55
ColorEffect=0
ContrastAmount=0.65
ContrastEffect=1
IntensityAmount=0.1
IntensityEffect=2

[ColorEffects:Inactive]
ChangeSelectionColor=true
Color={bg_backdrop}
ColorAmount=0.025
ColorEffect=2
ContrastAmount=0.1
ContrastEffect=2
Enable=false
IntensityAmount=0
IntensityEffect=0

[Colors:Button]
BackgroundAlternate={bg_sunken}
BackgroundNormal={bg_elev1}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_sec}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_pri}
ForegroundPositive={pos}
ForegroundVisited={visited}

[Colors:Complementary]
BackgroundAlternate={bg_sunken}
BackgroundNormal={bg_win}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_sec}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_pri}
ForegroundPositive={pos}
ForegroundVisited={visited}

[Colors:Header]
BackgroundAlternate={bg_sunken}
BackgroundNormal={bg_win}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_sec}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_pri}
ForegroundPositive={pos}
ForegroundVisited={visited}

[Colors:Header][Inactive]
BackgroundAlternate={bg_sunken}
BackgroundNormal={bg_backdrop}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_muted}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_sec}
ForegroundPositive={pos}
ForegroundVisited={visited}

[Colors:Selection]
BackgroundAlternate={sel_alt}
BackgroundNormal={sel_bg}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={fg_on_accent}
ForegroundInactive={fg_on_accent}
ForegroundLink={fg_on_accent}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_on_accent}
ForegroundPositive={pos}
ForegroundVisited={fg_on_accent}

[Colors:Tooltip]
BackgroundAlternate={bg_elev1}
BackgroundNormal={bg_elev2}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_sec}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_pri}
ForegroundPositive={pos}
ForegroundVisited={visited}

[Colors:View]
BackgroundAlternate={bg_sunken}
BackgroundNormal={bg_elev1}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_sec}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_pri}
ForegroundPositive={pos}
ForegroundVisited={visited}

[Colors:Window]
BackgroundAlternate={bg_sunken}
BackgroundNormal={bg_win}
DecorationFocus={accent}
DecorationHover={hover}
ForegroundActive={link}
ForegroundInactive={fg_sec}
ForegroundLink={link}
ForegroundNegative={neg}
ForegroundNeutral={neu}
ForegroundNormal={fg_pri}
ForegroundPositive={pos}
ForegroundVisited={visited}

[General]
AccentColor={accent}
ColorScheme={scheme_id}
Name={name}
shadeSortColumn=true

[KDE]
contrast=4

[WM]
activeBackground={bg_win}
activeBlend={fg_pri}
activeForeground={fg_pri}
inactiveBackground={bg_backdrop}
inactiveBlend={fg_muted}
inactiveForeground={fg_sec}
"""


def build_konsole_colorscheme(data: dict) -> str:
    ui = data["ui"]
    a = data["ansi16"]
    bg = hex_to_rgb(ui["bg.canvas"]["hex"])
    bg_faint = hex_to_rgb(ui["bg.surface.elev1"]["hex"])
    bg_intense = hex_to_rgb(ui["bg.surface.sunken"]["hex"] if data["mode"] == "light" else ui["bg.void"]["hex"])
    fg = hex_to_rgb(ui["fg.primary"]["hex"])
    fg_faint = hex_to_rgb(ui["fg.secondary"]["hex"])

    lines = [
        "[Background]", f"Color={bg}", "",
        "[BackgroundFaint]", f"Color={bg_faint}", "",
        "[BackgroundIntense]", f"Color={bg_intense}", "",
    ]
    for i in range(8):
        c_norm = hex_to_rgb(a[f"{i:02d}"])
        c_int = hex_to_rgb(a[f"{i + 8:02d}"])
        lines += [
            f"[Color{i}]", f"Color={c_norm}", "",
            f"[Color{i}Faint]", f"Color={c_norm}", "",
            f"[Color{i}Intense]", f"Color={c_int}", "",
        ]
    lines += [
        "[Foreground]", f"Color={fg}", "",
        "[ForegroundFaint]", f"Color={fg_faint}", "",
        "[ForegroundIntense]", "Bold=true", f"Color={fg}", "",
        "[General]",
        "Anchor=0.5,0.5",
        "Blur=false",
        f"Description={data['name']} ({data['title_ru']})",
        "FillStyle=Tile",
        "Opacity=1",
        "Wallpaper=",
        "WallpaperFlipType=NoFlip",
        "WallpaperOpacity=1",
        "",
    ]
    return "\n".join(lines)


def build_konsole_profile(data: dict, scheme_id: str) -> str:
    ui = data["ui"]
    is_light = data["mode"] == "light"
    cursor = hex_to_rgb(ui["amber.cognac"]["hex"] if is_light else ui["oil.irid_teal"]["hex"])
    cursor_txt = hex_to_rgb(ui["fg.on_amber"]["hex"] if is_light else ui["fg.on_oil_bright"]["hex"])
    return f"""[Appearance]
AntiAliasFonts=true
BoldIntense=true
ColorScheme={scheme_id}
Font=JetBrains Mono,13,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
LineSpacing=1
UseFontLineChararacters=true

[Cursor Options]
CursorShape=0
UseCustomCursorColor=true
CustomCursorColor={cursor}
CustomCursorTextColor={cursor_txt}

[General]
Command=/bin/bash
Name={data['name']}
Parent=FALLBACK/
TerminalColumns=110
TerminalRows=30

[Scrolling]
HistoryMode=1
HistorySize=10000
ScrollBarPosition=2
"""


def build_ghostty(data: dict) -> str:
    ui = data["ui"]
    a = data["ansi16"]
    is_light = data["mode"] == "light"
    sel_bg = ui["amber.tint_bg"]["hex"] if is_light else ui["oil.tint_bg"]["hex"]
    cursor = ui["amber.cognac"]["hex"] if is_light else ui["oil.irid_teal"]["hex"]
    lines = [
        f"# Kensan Linux 0.0.7 — Ghostty theme: {data['name']}",
        f"background = {ui['bg.canvas']['hex']}",
        f"foreground = {ui['fg.primary']['hex']}",
        f"cursor-color = {cursor}",
        f"selection-background = {sel_bg}",
        f"selection-foreground = {ui['fg.primary']['hex']}",
        "alpha-blending = linear-corrected",
    ]
    for i in range(16):
        lines.append(f"palette = {i}={a[f'{i:02d}']}")
    return "\n".join(lines) + "\n"


def build_foot(data: dict) -> str:
    ui = data["ui"]
    a = data["ansi16"]
    lines = [
        f"# Kensan Linux 0.0.7 — Foot theme: {data['name']}",
        "[colors]",
        f"background={ui['bg.canvas']['hex'].lstrip('#')}",
        f"foreground={ui['fg.primary']['hex'].lstrip('#')}",
    ]
    for i in range(8):
        lines.append(f"regular{i}={a[f'{i:02d}'].lstrip('#')}")
    for i in range(8):
        lines.append(f"bright{i}={a[f'{i + 8:02d}'].lstrip('#')}")
    return "\n".join(lines) + "\n"


def main() -> None:
    here = Path(__file__).resolve().parent
    tokens = json.loads((here / "tokens.json").read_text(encoding="utf-8"))
    for tid, scheme_id in (("ossa-alba", "OssaAlba"), ("ossa-nigra", "OssaNigra")):
        data = tokens["themes"][tid]
        (here / f"{scheme_id}.colors").write_text(build_kde_colors(tid, data), encoding="utf-8")
        (here / f"{scheme_id}.colorscheme").write_text(build_konsole_colorscheme(data), encoding="utf-8")
        (here / f"{scheme_id}.profile").write_text(build_konsole_profile(data, scheme_id), encoding="utf-8")
        (here / f"ghostty-{tid}").write_text(build_ghostty(data), encoding="utf-8")
        (here / f"foot-{tid}.ini").write_text(build_foot(data), encoding="utf-8")


if __name__ == "__main__":
    main()
