"""Pure window-fit math (no Qt / Win32) so it is unit-testable."""
from __future__ import annotations


def aspect_ok(cur_w: int, cur_h: int, vw: int, vh: int, tol: float = 0.02) -> bool:
    """True if the window client area already matches the video aspect ratio."""
    if min(cur_w, cur_h, vw, vh) <= 0:
        return True
    return abs(cur_w / cur_h - vw / vh) / (vw / vh) <= tol


def fit_size(cur_w: int, cur_h: int, vw: int, vh: int, max_w: int, max_h: int) -> tuple[int, int]:
    """New client size for a video of vw x vh: keep the window's long side, match the
    video aspect ratio, and never exceed max_w x max_h."""
    long_side = max(cur_w, cur_h)
    if vw >= vh:
        w, h = long_side, round(long_side * vh / vw)
    else:
        h, w = long_side, round(long_side * vw / vh)
    scale = min(1.0, max_w / w, max_h / h) if max_w > 0 and max_h > 0 else 1.0
    return max(round(w * scale), 1), max(round(h * scale), 1)
