"""Deterministic vector-stroke rasterizer + [S1..Sk] connected-component spatial grounding for StudyBoard v2."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def stroke_bbox(stroke: dict[str, Any]) -> tuple[float, float, float, float] | None:
    pts = stroke.get("pts") or []
    if not pts:
        return None
    xs = [float(p[0]) for p in pts]
    ys = [float(p[1]) for p in pts]
    pad = float(stroke.get("w", 2.4)) * 2.0
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def _boxes_dist(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    dx = max(0.0, max(a[0] - b[2], b[0] - a[2]))
    dy = max(0.0, max(a[1] - b[3], b[1] - a[3]))
    # Horizontal gap within an equation line is merged more eagerly than vertical line gap
    return math.hypot(dx * 0.65, dy * 1.35)


def cluster_strokes(
    strokes: list[dict[str, Any]],
    merge_dist: float = 36.0,
) -> list[dict[str, Any]]:
    """Group strokes into spatial expression clusters S1..Sk ordered top-to-bottom, left-to-right."""
    boxes: list[tuple[int, tuple[float, float, float, float]]] = []
    for idx, s in enumerate(strokes):
        bb = stroke_bbox(s)
        if bb is not None:
            boxes.append((idx, bb))
    if not boxes:
        return []

    n = len(boxes)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for i in range(n):
        for j in range(i + 1, n):
            if _boxes_dist(boxes[i][1], boxes[j][1]) <= merge_dist:
                union(i, j)

    groups: dict[int, list[tuple[int, tuple[float, float, float, float]]]] = {}
    for idx_in_boxes, item in enumerate(boxes):
        groups.setdefault(find(idx_in_boxes), []).append(item)

    merged: list[dict[str, Any]] = []
    for items in groups.values():
        x1 = min(it[1][0] for it in items)
        y1 = min(it[1][1] for it in items)
        x2 = max(it[1][2] for it in items)
        y2 = max(it[1][3] for it in items)
        merged.append(
            {
                "world_bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                "stroke_count": len(items),
                "last_stroke_idx": max(it[0] for it in items),
            }
        )

    # Sort reading order: bucket y1 into ~45px bands, then sort x1
    merged.sort(key=lambda c: (round(c["world_bbox"][1] / 45.0), c["world_bbox"][0]))
    for idx, c in enumerate(merged, 1):
        c["cluster_id"] = f"S{idx}"
    return merged


def render_page_views(
    strokes: list[dict[str, Any]],
    out_dir: Path,
    prefix: str = "page-001",
    focus_tail: int = 25,
) -> dict[str, Any]:
    """Render clean `full.png`, cropped `focus.png`, and `[S1..Sk]` grid-annotated `tutor.png`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    clusters = cluster_strokes(strokes)

    full_path = out_dir / f"{prefix}.full.png"
    focus_path = out_dir / f"{prefix}.focus.png"
    tutor_path = out_dir / f"{prefix}.tutor.png"

    all_bbs = [stroke_bbox(s) for s in strokes]
    valid_bbs = [b for b in all_bbs if b is not None]
    if not valid_bbs:
        blank = Image.new("RGB", (900, 600), "white")
        for p in (full_path, focus_path, tutor_path):
            blank.save(p, "PNG")
        return {
            "empty": True,
            "clusters": [],
            "full_png": str(full_path),
            "focus_png": str(focus_path),
            "tutor_png": str(tutor_path),
        }

    wx1 = min(b[0] for b in valid_bbs)
    wy1 = min(b[1] for b in valid_bbs)
    wx2 = max(b[2] for b in valid_bbs)
    wy2 = max(b[3] for b in valid_bbs)

    full_img, transform = _rasterize_region(strokes, (wx1, wy1, wx2, wy2), margin=56, target_max_dim=1800)
    full_img.save(full_path, "PNG")

    # Focus crop: bounding box of the last `focus_tail` strokes (falling back to latest valid strokes)
    tail_bbs = [stroke_bbox(s) for s in strokes[-focus_tail:]]
    v_tail = [b for b in tail_bbs if b is not None]
    if not v_tail:
        v_tail = valid_bbs[-focus_tail:]
    fx1 = min(b[0] for b in v_tail)
    fy1 = min(b[1] for b in v_tail)
    fx2 = max(b[2] for b in v_tail)
    fy2 = max(b[3] for b in v_tail)
    focus_img, _ = _rasterize_region(strokes, (fx1, fy1, fx2, fy2), margin=64, target_max_dim=1400)
    focus_img.save(focus_path, "PNG")

    # Tutor overlay view: faint A-H / 1-12 coordinate grid + deterministic [S1..Sk] cluster boxes
    tutor_img = full_img.copy()
    _draw_tutor_overlay(tutor_img, clusters, transform)
    tutor_img.save(tutor_path, "PNG")

    return {
        "empty": False,
        "world_bounds": [round(wx1, 1), round(wy1, 1), round(wx2, 1), round(wy2, 1)],
        "clusters": clusters,
        "full_png": str(full_path),
        "focus_png": str(focus_path),
        "tutor_png": str(tutor_path),
    }


def _rasterize_region(
    strokes: list[dict[str, Any]],
    world_box: tuple[float, float, float, float],
    margin: int = 56,
    target_max_dim: int = 1800,
) -> tuple[Image.Image, dict[str, float]]:
    wx1, wy1, wx2, wy2 = world_box
    ww = max(120.0, wx2 - wx1)
    wh = max(100.0, wy2 - wy1)

    scale = min(2.0, max(0.05, (target_max_dim - 2 * margin) / max(ww, wh)))
    if max(ww, wh) * scale + 2 * margin > 2400:
        scale = (2400 - 2 * margin) / max(ww, wh)
    img_w = min(2400, max(480, int(round(ww * scale + 2 * margin))))
    img_h = min(2400, max(360, int(round(wh * scale + 2 * margin))))

    img = Image.new("RGB", (img_w, img_h), "white")
    draw = ImageDraw.Draw(img)

    def to_px(x: float, y: float) -> tuple[float, float]:
        return ((x - wx1) * scale + margin, (y - wy1) * scale + margin)

    for s in strokes:
        pts = s.get("pts") or []
        if not pts:
            continue
        col = s.get("c") or "#161616"
        base_w = float(s.get("w", 2.4))
        if len(pts) == 1:
            px, py = to_px(float(pts[0][0]), float(pts[0][1]))
            pr = float(pts[0][2]) if len(pts[0]) > 2 else 0.5
            r = max(1.2, base_w * (0.55 + 0.85 * pr) * scale * 0.5)
            draw.ellipse((px - r, py - r, px + r, py + r), fill=col)
            continue
        for i in range(1, len(pts)):
            p0, p1 = pts[i - 1], pts[i]
            x0, y0 = to_px(float(p0[0]), float(p0[1]))
            x1, y1 = to_px(float(p1[0]), float(p1[1]))
            pr0 = float(p0[2]) if len(p0) > 2 else 0.5
            pr1 = float(p1[2]) if len(p1) > 2 else 0.5
            lw = max(1, int(round(base_w * (0.55 + 0.85 * ((pr0 + pr1) * 0.5)) * scale)))
            draw.line((x0, y0, x1, y1), fill=col, width=lw)
            r = lw * 0.45
            draw.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=col)

    return img, {"wx1": wx1, "wy1": wy1, "scale": scale, "margin": float(margin)}


def _draw_tutor_overlay(
    img: Image.Image,
    clusters: list[dict[str, Any]],
    tr: dict[str, float],
) -> None:
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    w, h = img.size

    # 8x8 faint margin grid (A-H columns, 1-8 rows)
    cols = "ABCDEFGH"
    for ci, ch in enumerate(cols):
        gx = int(round((ci + 0.5) * w / len(cols)))
        lx = int(round(ci * w / len(cols)))
        if ci > 0:
            draw.line((lx, 0, lx, h), fill="#eef1f6", width=1)
        draw.text((gx - 4, 4), ch, fill="#9aa5b4", font=font)

    for ri in range(8):
        gy = int(round((ri + 0.5) * h / 8))
        ly = int(round(ri * h / 8))
        if ri > 0:
            draw.line((0, ly, w, ly), fill="#eef1f6", width=1)
        draw.text((6, gy - 5), str(ri + 1), fill="#9aa5b4", font=font)

    # Numbered cluster bounding boxes [S1..Sk]
    for c in clusters:
        bx1, by1, bx2, by2 = c["world_bbox"]
        px1 = (bx1 - tr["wx1"]) * tr["scale"] + tr["margin"] - 4
        py1 = (by1 - tr["wy1"]) * tr["scale"] + tr["margin"] - 4
        px2 = (bx2 - tr["wx1"]) * tr["scale"] + tr["margin"] + 4
        py2 = (by2 - tr["wy1"]) * tr["scale"] + tr["margin"] + 4
        draw.rectangle((px1, py1, px2, py2), outline="#3b82f6", width=1)
        tag = c["cluster_id"]
        tw = 8 + 6 * len(tag)
        ly = max(2, py1 - 14)
        draw.rectangle((px1, ly, px1 + tw, ly + 13), fill="#eff6ff", outline="#3b82f6")
        draw.text((px1 + 3, ly + 1), tag, fill="#1d4ed8", font=font)
