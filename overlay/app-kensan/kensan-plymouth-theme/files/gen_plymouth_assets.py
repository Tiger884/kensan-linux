#!/usr/bin/env python3
"""Deterministic RGBA PNG asset generator for Kensan Plymouth theme (stdlib only)."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import sys
import zlib


def write_png(path: Path, width: int, height: int, pixel_fn) -> None:
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type 0 (None)
        for x in range(width):
            r, g, b, a = pixel_fn(x, y, width, height)
            raw.extend((r, g, b, a))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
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


def make_logo(out_dir: Path) -> None:
    def px(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
        fx, fy = x + 0.5, y + 0.5
        col = (0, 0, 0, 0)
        # Outer rounded container (#111E22 with #172A30 border)
        d_box = _rounded_rect_sdf(fx, fy, 64.0, 64.0, 56.0, 56.0, 24.0)
        if d_box < 1.0:
            col = _blend(col, (17, 30, 34), 1.0 - max(0.0, d_box))
        d_border = abs(d_box + 2.0) - 1.5
        if d_border < 1.0:
            col = _blend(col, (23, 42, 48), 1.0 - max(0.0, d_border))

        # Diamond L1 norm distance around (64, 64)
        l1 = abs(fx - 64.0) + abs(fy - 64.0)
        if l1 < 28.0:
            col = _blend(col, (23, 42, 48), min(1.0, 28.0 - l1))
        d_ring = abs(l1 - 40.0) - 2.4
        if d_ring < 1.0:
            t = (fx + fy) / 256.0
            cyan = (_clamp(28 * (1 - t)), _clamp(216 * (1 - t) + 184 * t), _clamp(224 * (1 - t) + 196 * t))
            col = _blend(col, cyan, 1.0 - max(0.0, d_ring))

        # 'K' glyph strokes (#E6F4F5)
        d_k = min(
            _dist_seg(fx, fy, 50.0, 44.0, 50.0, 84.0),
            _dist_seg(fx, fy, 50.0, 64.0, 78.0, 44.0),
            _dist_seg(fx, fy, 58.0, 58.0, 80.0, 84.0),
        ) - 3.1
        if d_k < 1.0:
            col = _blend(col, (230, 244, 245), 1.0 - max(0.0, d_k))

        # Top apex highlight dot (#1CD8E0)
        d_dot = math.hypot(fx - 64.0, fy - 24.0) - 3.8
        if d_dot < 1.0:
            col = _blend(col, (28, 216, 224), 1.0 - max(0.0, d_dot))
        return col

    write_png(out_dir / "logo.png", 128, 128, px)


def make_pill(out_dir: Path, name: str, w: int, h: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> None:
    def px(x: int, y: int, width: int, height: int) -> tuple[int, int, int, int]:
        d = _rounded_rect_sdf(x + 0.5, y + 0.5, width / 2.0, height / 2.0, width / 2.0, height / 2.0, height / 2.0)
        if d >= 1.0:
            return (0, 0, 0, 0)
        t = x / max(1, width - 1)
        fg = (
            _clamp(c1[0] * (1 - t) + c2[0] * t),
            _clamp(c1[1] * (1 - t) + c2[1] * t),
            _clamp(c1[2] * (1 - t) + c2[2] * t),
        )
        return _blend((0, 0, 0, 0), fg, 1.0 - max(0.0, d))

    write_png(out_dir / name, w, h, px)


def make_entry_box(out_dir: Path) -> None:
    def px(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
        d = _rounded_rect_sdf(x + 0.5, y + 0.5, w / 2.0, h / 2.0, w / 2.0 - 1.0, h / 2.0 - 1.0, 8.0)
        col = (0, 0, 0, 0)
        if d < 1.0:
            col = _blend(col, (17, 30, 34), 1.0 - max(0.0, d))
        db = abs(d + 1.0) - 1.0
        if db < 1.0:
            col = _blend(col, (0, 184, 196), 1.0 - max(0.0, db))
        return col

    write_png(out_dir / "entry_box.png", 320, 38, px)


def make_bullet(out_dir: Path) -> None:
    def px(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
        d = math.hypot(x + 0.5 - w / 2.0, y + 0.5 - h / 2.0) - 3.6
        if d >= 1.0:
            return (0, 0, 0, 0)
        return _blend((0, 0, 0, 0), (28, 216, 224), 1.0 - max(0.0, d))

    write_png(out_dir / "bullet.png", 10, 10, px)


def main() -> int:
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    make_logo(out_dir)
    make_pill(out_dir, "progress_box.png", 280, 6, (23, 42, 48), (23, 42, 48))
    make_pill(out_dir, "progress_bar.png", 280, 6, (0, 184, 196), (28, 216, 224))
    make_entry_box(out_dir)
    make_bullet(out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
