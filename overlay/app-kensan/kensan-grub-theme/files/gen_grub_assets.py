#!/usr/bin/env python3
"""Fast deterministic PNG asset generator for Kensan Linux GRUB2 theme (stdlib only)."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import sys
import zlib


def write_png_rows(path: Path, width: int, height: int, rows: list[bytes]) -> None:
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw.extend(row)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def _clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))


def _blend(bg: tuple[int, int, int, int], fg: tuple[int, int, int], alpha: float) -> tuple[int, int, int, int]:
    a = max(0.0, min(1.0, alpha))
    if a <= 0.0:
        return bg
    inv = 1.0 - a
    out_a = a + (bg[3] / 255.0) * inv
    if out_a <= 0.0:
        return (0, 0, 0, 0)
    r = (fg[0] * a + bg[0] * (bg[3] / 255.0) * inv) / out_a
    g = (fg[1] * a + bg[1] * (bg[3] / 255.0) * inv) / out_a
    b = (fg[2] * a + bg[2] * (bg[3] / 255.0) * inv) / out_a
    return (_clamp(r), _clamp(g), _clamp(b), _clamp(out_a * 255.0))


def _dist_seg(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _rounded_rect_sdf(px: float, py: float, cx: float, cy: float, hw: float, hh: float, r: float) -> float:
    qx = abs(px - cx) - (hw - r)
    qy = abs(py - cy) - (hh - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def make_solid(path: Path, w: int, h: int, rgba: tuple[int, int, int, int]) -> None:
    row = bytes(rgba) * w
    write_png_rows(path, w, h, [row] * h)


def make_background(out_dir: Path) -> None:
    # Fast 1280x720 dark-teal Binsui gradient with crisp geometric horizon & subtle cyan top glow
    w, h = 1280, 720
    rows: list[bytes] = []
    cx, cy = w * 0.5, h * 0.18
    for y in range(h):
        ty = y / (h - 1)
        # Base vertical dark-teal gradient (#0B1417 -> #111E22 -> #080F12)
        base_r = 11.0 + 5.0 * (1.0 - abs(ty - 0.45) * 1.8)
        base_g = 20.0 + 9.0 * (1.0 - abs(ty - 0.45) * 1.8)
        base_b = 23.0 + 11.0 * (1.0 - abs(ty - 0.45) * 1.8)
        row = bytearray(w * 4)
        # Subtle cyan ridge line across lower screen
        ridge_y = int(560 - 110 * math.sin(ty * math.pi))
        dy2 = ((y - cy) / (h * 0.52)) ** 2
        for x in range(w):
            # Subtle top-center cyan aura
            dx2 = ((x - cx) / (w * 0.48)) ** 2
            d2 = dx2 + dy2
            glow = max(0.0, 1.0 - d2) ** 2 * 0.14
            # Geometric Binsui strata polygon in lower third
            strata_y = 590 - int(x * 0.14) if x < 540 else 514 + int((x - 540) * 0.08) if x < 920 else 544 - int((x - 920) * 0.16)
            r, g, b = base_r, base_g, base_b
            if y > strata_y:
                r += 4.0
                g += 8.0
                b += 10.0
            elif abs(y - strata_y) <= 1:
                r += 0.0 * 0.25
                g += 46.0
                b += 50.0
            r += glow * 0.0
            g += glow * 184.0
            b += glow * 196.0
            idx = x * 4
            row[idx] = _clamp(r)
            row[idx + 1] = _clamp(g)
            row[idx + 2] = _clamp(b)
            row[idx + 3] = 255
        rows.append(bytes(row))
    write_png_rows(out_dir / "background.png", w, h, rows)


def make_logo(out_dir: Path) -> None:
    size = 96
    scale = size / 128.0
    rows: list[bytes] = []
    for y in range(size):
        row = bytearray(size * 4)
        fy = (y + 0.5) / scale
        for x in range(size):
            fx = (x + 0.5) / scale
            col = (0, 0, 0, 0)
            d_box = _rounded_rect_sdf(fx, fy, 64.0, 64.0, 56.0, 56.0, 24.0)
            if d_box < 1.5:
                col = _blend(col, (17, 30, 34), 1.0 - max(0.0, d_box / 1.5))
            d_border = abs(d_box + 2.0) - 1.6
            if d_border < 1.2:
                col = _blend(col, (23, 42, 48), 1.0 - max(0.0, d_border / 1.2))
            l1 = abs(fx - 64.0) + abs(fy - 64.0)
            if l1 < 28.0:
                col = _blend(col, (23, 42, 48), min(1.0, 28.0 - l1))
            d_ring = abs(l1 - 40.0) - 2.6
            if d_ring < 1.2:
                t = (fx + fy) / 256.0
                cyan = (_clamp(28 * (1 - t)), _clamp(216 * (1 - t) + 184 * t), _clamp(224 * (1 - t) + 196 * t))
                col = _blend(col, cyan, 1.0 - max(0.0, d_ring / 1.2))
            d_k = min(
                _dist_seg(fx, fy, 50.0, 44.0, 50.0, 84.0),
                _dist_seg(fx, fy, 50.0, 64.0, 78.0, 44.0),
                _dist_seg(fx, fy, 58.0, 58.0, 80.0, 84.0),
            ) - 3.2
            if d_k < 1.2:
                col = _blend(col, (230, 244, 245), 1.0 - max(0.0, d_k / 1.2))
            d_dot = math.hypot(fx - 64.0, fy - 24.0) - 4.0
            if d_dot < 1.2:
                col = _blend(col, (28, 216, 224), 1.0 - max(0.0, d_dot / 1.2))
            idx = x * 4
            row[idx : idx + 4] = bytes(col)
        rows.append(bytes(row))
    write_png_rows(out_dir / "logo.png", size, size, rows)


def make_nine_slice(out_dir: Path, prefix: str, fill: tuple[int, int, int, int], border: tuple[int, int, int, int], left_accent: tuple[int, int, int, int] | None = None) -> None:
    make_solid(out_dir / f"{prefix}_c.png", 4, 4, fill)
    make_solid(out_dir / f"{prefix}_n.png", 4, 2, border)
    make_solid(out_dir / f"{prefix}_s.png", 4, 2, border)
    make_solid(out_dir / f"{prefix}_e.png", 2, 4, border)
    make_solid(out_dir / f"{prefix}_w.png", 4 if left_accent else 2, 4, left_accent or border)
    make_solid(out_dir / f"{prefix}_nw.png", 4 if left_accent else 2, 2, left_accent or border)
    make_solid(out_dir / f"{prefix}_sw.png", 4 if left_accent else 2, 2, left_accent or border)
    make_solid(out_dir / f"{prefix}_ne.png", 2, 2, border)
    make_solid(out_dir / f"{prefix}_se.png", 2, 2, border)


def main() -> int:
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    make_background(out_dir)
    make_logo(out_dir)
    # Menu card: #111E22 @ 92% alpha with #172A30 border
    make_nine_slice(out_dir, "menu", (17, 30, 34, 235), (28, 52, 60, 255))
    # Selected row: #172A30 fill with bright #00B8C4 4px left accent bar
    make_nine_slice(out_dir, "select", (23, 42, 48, 250), (0, 184, 196, 180), left_accent=(0, 184, 196, 255))
    # Progress bar & scrollbar
    make_solid(out_dir / "progress_bar_c.png", 4, 6, (23, 42, 48, 255))
    make_solid(out_dir / "progress_highlight_c.png", 4, 6, (0, 184, 196, 255))
    make_solid(out_dir / "scrollbar_thumb_c.png", 6, 16, (0, 184, 196, 220))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
