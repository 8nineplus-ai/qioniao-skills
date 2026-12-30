#!/usr/bin/env python3
"""
infinite_scroll_studio.py (v1.0.0)
Seamless 360-Degree Circular Living Scroll Stitcher, Animator, Spatial Audio Mixer & Packager.

Author: 陈磊 (Lei Chan) · 雀鸟电影公司 (Qioniao Film Company)
Xiaohongshu: @雀鸟
Repository: https://github.com/8nineplus-ai/qioniao-skills
License: MIT

Subcommands:
  1) stitch  Sub-pixel phaseCorrelate + multi-band LAB matching + double-sided circular closing seam -> 360° seamless panorama
  2) grid    Overlay coordinate grid on the master panorama to annotate micro-stage rooms & sprite coordinates
  3) render  Constant-velocity circular horizontal pan (Frame N == Frame 0) with 2x2 micro-stage rooms,
             2x2 green-screen sprites (antipode-wrapped travel or in-place cycle), swaying lanterns & drifting mist
  4) qa      Verify circular panorama seam & rendered video loop closure visually (contact sheet + metrics)
  5) audio   48 kHz 32-bit float circular spatial audio mixer (camera-locked stereo panning + circular-padded mastering + lossless video mux)
  6) pack    Export multi-platform deliverables (2x double-loop 3:4 / 9:16 / 16:9 MP4, <=5MB spotlight GIF, hero PNG)
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np

TAU = 2.0 * math.pi
STRIP_META_FLAGS = ["-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1"]


def _require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Missing required executable `{name}` in PATH.")
    return path


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\nSTDERR:\n{res.stderr}")
    return res


def _write_image(path: Path, img: np.ndarray, params: list[int] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(path), img, params or [])
    if not ok or not path.exists() or path.stat().st_size == 0:
        raise OSError(f"Failed to write image: {path}")


def _resolve_path(base_dir: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (base_dir / p).resolve()


def _load_config(path: Path) -> tuple[dict[str, Any], Path]:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    return cfg, path.resolve().parent


def _validate_bands(band_edges: list[int], h: int) -> list[int]:
    if len(band_edges) < 2 or band_edges[0] != 0 or band_edges[-1] != h:
        raise ValueError(f"bands must start at 0 and end at canvas_height ({h}), got {band_edges}")
    if any(band_edges[i] >= band_edges[i + 1] for i in range(len(band_edges) - 1)):
        raise ValueError(f"bands must be strictly increasing, got {band_edges}")
    return band_edges


# =============================================================================
# 1. STITCH — Sub-pixel alignment + 3-band LAB matching + double-sided closing seam
# =============================================================================

def _phase_align(ref_ov: np.ndarray, mov_ov: np.ndarray, max_shift: float = 12.0) -> tuple[float, float, float]:
    h = min(ref_ov.shape[0], mov_ov.shape[0])
    w = min(ref_ov.shape[1], mov_ov.shape[1])
    if h < 16 or w < 16:
        return 0.0, 0.0, 0.0
    g1 = cv2.cvtColor(ref_ov[:h, :w], cv2.COLOR_BGR2GRAY).astype(np.float32)
    g2 = cv2.cvtColor(mov_ov[:h, :w], cv2.COLOR_BGR2GRAY).astype(np.float32)
    if float(g1.std()) < 1e-4 or float(g2.std()) < 1e-4:
        return 0.0, 0.0, 0.0
    win = cv2.createHanningWindow((w, h), cv2.CV_32F)
    (dx, dy), resp = cv2.phaseCorrelate(g2 * win, g1 * win)
    if not (math.isfinite(dx) and math.isfinite(dy) and math.isfinite(resp)) or resp <= 0.0:
        return 0.0, 0.0, 0.0
    dx = float(np.clip(dx, -max_shift, max_shift))
    dy = float(np.clip(dy, -max_shift, max_shift))
    return dx, dy, float(resp)


def _shift_img(img: np.ndarray, dx: float, dy: float) -> np.ndarray:
    mat = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32)
    return cv2.warpAffine(img, mat, (img.shape[1], img.shape[0]), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _warp_double_sided(
    img: np.ndarray,
    dx_l: float,
    dy_l: float,
    x_l: float,
    dx_r: float,
    dy_r: float,
    x_r: float,
) -> np.ndarray:
    """Smooth horizontal warp anchoring left overlap to (dx_l, dy_l) and right overlap to (dx_r, dy_r)."""
    h, w = img.shape[:2]
    xs = np.arange(w, dtype=np.float32)
    t = np.clip((xs - x_l) / max(x_r - x_l, 1.0), 0.0, 1.0)
    dx_x = dx_l * (1.0 - t) + dx_r * t
    dy_x = dy_l * (1.0 - t) + dy_r * t
    map_x = np.broadcast_to((xs - dx_x)[None, :], (h, w)).astype(np.float32)
    map_y = (np.arange(h, dtype=np.float32)[:, None] - dy_x[None, :]).astype(np.float32)
    return cv2.remap(img, map_x, map_y, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _smooth_band_weights(h: int, band_edges: list[int]) -> np.ndarray:
    """Compute smooth vertical sigmoid blending weights across architectural bands."""
    if len(band_edges) < 3:
        return np.ones((h, 1), dtype=np.float32)
    y = np.arange(h, dtype=np.float32)
    splits = [float(e) for e in band_edges[1:-1]]
    sigs = [1.0 / (1.0 + np.exp(-(y - s) / max(h * 0.012, 8.0))) for s in splits]
    weights = []
    prev = np.zeros_like(y)
    for s in sigs:
        weights.append((1.0 - prev) * (1.0 - s) if len(weights) == 0 else prev * (1.0 - s))
        prev = s
    weights.append(prev)
    w = np.stack(weights, axis=1)
    return w / np.maximum(w.sum(axis=1, keepdims=True), 1e-6)


def _band_lab_match(
    img: np.ndarray,
    ref_ov: np.ndarray,
    mov_ov: np.ndarray,
    band_edges: list[int],
    strength: float = 0.85,
) -> np.ndarray:
    h = img.shape[0]
    edges = _validate_bands(band_edges, h)
    lab_ref = cv2.cvtColor(ref_ov, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_mov = cv2.cvtColor(mov_ov, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_img = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    bw = _smooth_band_weights(h, edges)
    n_bands = bw.shape[1]

    ref_stats, mov_stats = [], []
    for i in range(n_bands):
        y0, y1 = edges[i], edges[i + 1]
        rsub = lab_ref[y0:y1].reshape(-1, 3)
        msub = lab_mov[y0:y1].reshape(-1, 3)
        ref_stats.append((rsub.mean(axis=0), rsub.std(axis=0) + 1e-5))
        mov_stats.append((msub.mean(axis=0), msub.std(axis=0) + 1e-5))

    out_lab = np.zeros_like(lab_img)
    for c in range(3):
        acc = np.zeros((h, img.shape[1]), dtype=np.float32)
        for i in range(n_bands):
            mr, sr = ref_stats[i][0][c], ref_stats[i][1][c]
            mm, sm = mov_stats[i][0][c], mov_stats[i][1][c]
            ratio = float(np.clip(sr / sm, 0.84, 1.18))
            acc += ((lab_img[:, :, c] - mm) * ratio + mr) * bw[:, i:i + 1]
        out_lab[:, :, c] = np.clip(lab_img[:, :, c] * (1.0 - strength) + acc * strength, 0, 255)
    return cv2.cvtColor(out_lab.astype(np.uint8), cv2.COLOR_LAB2BGR)


def _dual_end_lab_match(
    seam_img: np.ndarray,
    ref_left: np.ndarray,
    mov_left: np.ndarray,
    ref_right: np.ndarray,
    mov_right: np.ndarray,
    x_l_center: float,
    x_r_center: float,
    band_edges: list[int],
    strength: float = 0.88,
) -> np.ndarray:
    left_m = _band_lab_match(seam_img, ref_left, mov_left, band_edges, strength=strength).astype(np.float32)
    right_m = _band_lab_match(seam_img, ref_right, mov_right, band_edges, strength=strength).astype(np.float32)
    xs = np.arange(seam_img.shape[1], dtype=np.float32)
    t = np.clip((xs - x_l_center) / max(x_r_center - x_l_center, 1.0), 0.0, 1.0)
    alpha_r = (0.5 - 0.5 * np.cos(math.pi * t))[None, :, None]
    return np.clip(left_m * (1.0 - alpha_r) + right_m * alpha_r, 0, 255).astype(np.uint8)


def _cosine_ramp(length: int, max_pad: int = 24) -> np.ndarray:
    if length < 2:
        raise ValueError(f"Overlap width must be >= 2 pixels, got {length}")
    pad = min(length // 6, max_pad, (length - 2) // 2)
    bl = length - 2 * pad
    ramp = np.zeros(length, dtype=np.float32)
    ramp[pad:pad + bl] = 0.5 - 0.5 * np.cos(math.pi * np.linspace(0.0, 1.0, bl, dtype=np.float32))
    ramp[pad + bl:] = 1.0
    return ramp


def _cosine_blend_horizontal(left_canvas: np.ndarray, right_img: np.ndarray, overlap: int) -> np.ndarray:
    """Cosine-feathered horizontal join between left_canvas and right_img sharing `overlap` columns."""
    wl = left_canvas.shape[1]
    wr = right_img.shape[1]
    if overlap == 0:
        return np.hstack([left_canvas, right_img])
    if overlap < 2 or overlap > min(wl, wr):
        raise ValueError(f"overlap must be 0 or in [2, {min(wl, wr)}], got {overlap}")
    w_r = _cosine_ramp(overlap, max_pad=24)[None, :, None]
    blended = left_canvas[:, wl - overlap:].astype(np.float32) * (1.0 - w_r) + right_img[:, :overlap].astype(np.float32) * w_r
    return np.hstack([left_canvas[:, :wl - overlap], np.clip(blended, 0, 255).astype(np.uint8), right_img[:, overlap:]])


def _subtle_crispness(img: np.ndarray, amount: float) -> np.ndarray:
    if amount <= 0.0:
        return img
    blur = cv2.GaussianBlur(img, (0, 0), 1.0)
    return cv2.addWeighted(img, 1.0 + amount, blur, -amount, 0)


def cmd_stitch(args: argparse.Namespace) -> None:
    cfg, cfg_dir = _load_config(Path(args.config))
    st_cfg = cfg["stitch"]
    target_h = int(cfg.get("canvas_height", 1728))
    if target_h < 16:
        raise ValueError(f"canvas_height must be >= 16, got {target_h}")
    band_edges = _validate_bands([int(b) for b in cfg.get("bands", [0, target_h // 2, (target_h * 3) // 4, target_h])], target_h)
    lab_strength = float(st_cfg.get("lab_strength", 0.85))
    crisp = float(st_cfg.get("crispness", 0.10))

    spans = st_cfg.get("spans", [])
    if not spans:
        raise ValueError("stitch.spans must contain at least one span image.")

    def load_span(spec: dict[str, Any]) -> np.ndarray:
        p = _resolve_path(cfg_dir, spec["path"])
        im = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if im is None:
            raise FileNotFoundError(f"Cannot read span image: {p}")
        w = int(spec.get("width", round(im.shape[1] * (target_h / im.shape[0]))))
        if w < 8:
            raise ValueError(f"Span width must be >= 8, got {w} for {p}")
        im = cv2.resize(im, (w, target_h), interpolation=cv2.INTER_LANCZOS4)
        return _subtle_crispness(im, crisp)

    canvas = load_span(spans[0])
    report: list[dict[str, Any]] = [{"span": spans[0]["path"], "width": canvas.shape[1], "dx": 0.0, "dy": 0.0}]

    for spec in spans[1:]:
        im = load_span(spec)
        ov = int(spec.get("overlap_left", round(im.shape[1] * 0.25)))
        if ov == 0:
            canvas = np.hstack([canvas, im])
            report.append({"span": spec["path"], "width": im.shape[1], "overlap_left": 0, "dx": 0.0, "dy": 0.0, "resp": 0.0})
            continue
        max_ov = min(canvas.shape[1], im.shape[1])
        if ov < 2 or ov > max_ov:
            raise ValueError(f"overlap_left must be 0 or in [2, {max_ov}], got {ov} for {spec['path']}")
        dx, dy, resp = _phase_align(canvas[:, -ov:], im[:, :ov])
        im_al = _shift_img(im, dx, dy)
        im_al = _band_lab_match(im_al, canvas[:, -ov:], im_al[:, :ov], band_edges, strength=lab_strength)
        canvas = _cosine_blend_horizontal(canvas, im_al, ov)
        report.append({"span": spec["path"], "width": im.shape[1], "overlap_left": ov, "dx": round(dx, 2), "dy": round(dy, 2), "resp": round(resp, 3)})

    # Optional circular closing seam tying right edge back to x=0
    seam_spec = st_cfg.get("closing_seam")
    if seam_spec:
        seam = load_span(seam_spec)
        ov_l = int(seam_spec.get("overlap_left", round(seam.shape[1] * 0.25)))
        ov_r = int(seam_spec.get("overlap_right", round(seam.shape[1] * 0.20)))
        if ov_l < 2 or ov_l > min(canvas.shape[1], seam.shape[1]):
            raise ValueError(f"closing_seam.overlap_left must be in [2, {min(canvas.shape[1], seam.shape[1])}], got {ov_l}")
        if ov_r < 2 or ov_r > min(canvas.shape[1], seam.shape[1]):
            raise ValueError(f"closing_seam.overlap_right must be in [2, {min(canvas.shape[1], seam.shape[1])}], got {ov_r}")
        if ov_l + ov_r >= seam.shape[1]:
            raise ValueError("closing_seam overlap_left + overlap_right must be smaller than seam width.")
        dx_l, dy_l, resp_l = _phase_align(canvas[:, -ov_l:], seam[:, :ov_l])
        dx_r, dy_r, resp_r = _phase_align(canvas[:, :ov_r], seam[:, -ov_r:])
        seam_w = _warp_double_sided(
            seam,
            dx_l=dx_l,
            dy_l=dy_l,
            x_l=ov_l * 0.5,
            dx_r=dx_r,
            dy_r=dy_r,
            x_r=seam.shape[1] - ov_r * 0.5,
        )
        seam_m = _dual_end_lab_match(
            seam_w,
            ref_left=canvas[:, -ov_l:],
            mov_left=seam_w[:, :ov_l],
            ref_right=canvas[:, :ov_r],
            mov_right=seam_w[:, -ov_r:],
            x_l_center=ov_l * 0.5,
            x_r_center=seam_w.shape[1] - ov_r * 0.5,
            band_edges=band_edges,
            strength=lab_strength,
        )
        joined = _cosine_blend_horizontal(canvas, seam_m, ov_l)
        tail_r = joined[:, -ov_r:].astype(np.float32)
        body = joined[:, :-ov_r].copy()
        head_r = body[:, :ov_r].astype(np.float32)
        w_head = _cosine_ramp(ov_r, max_pad=20)[None, :, None]
        body[:, :ov_r] = np.clip(tail_r * (1.0 - w_head) + head_r * w_head, 0, 255).astype(np.uint8)
        canvas = body
        report.append({
            "closing_seam": seam_spec["path"],
            "dx_left": round(dx_l, 2),
            "dy_left": round(dy_l, 2),
            "resp_left": round(resp_l, 3),
            "dx_right": round(dx_r, 2),
            "dy_right": round(dy_r, 2),
            "resp_right": round(resp_r, 3),
            "final_width": canvas.shape[1],
        })

    out_path = Path(args.out).resolve()
    _write_image(out_path, canvas, [cv2.IMWRITE_PNG_COMPRESSION, 4])

    seam_mae = float(np.abs(canvas[:, 0].astype(np.float32) - canvas[:, -1].astype(np.float32)).mean())
    print(json.dumps({
        "status": "ok",
        "output": str(out_path),
        "shape": [int(canvas.shape[1]), int(canvas.shape[0])],
        "wrap_edge_mae": round(seam_mae, 2),
        "steps": report,
    }, ensure_ascii=False, indent=2))


# =============================================================================
# 2. GRID — Coordinate Overlay Guide
# =============================================================================

def cmd_grid(args: argparse.Namespace) -> None:
    im = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if im is None:
        raise FileNotFoundError(args.image)
    h, w = im.shape[:2]
    step = max(20, int(args.step))
    out = im.copy()
    for x in range(step, w, step):
        cv2.line(out, (x, 0), (x, h), (0, 220, 255), 1)
        cv2.putText(out, str(x), (x + 4, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 3)
        cv2.putText(out, str(x), (x + 4, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 240, 255), 1)
    for y in range(step, h, step):
        cv2.line(out, (0, y), (w, y), (0, 220, 255), 1)
        cv2.putText(out, str(y), (6, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 3)
        cv2.putText(out, str(y), (6, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 240, 255), 1)
    out_path = Path(args.out).resolve()
    _write_image(out_path, out, [cv2.IMWRITE_JPEG_QUALITY, 86])
    print(json.dumps({"status": "ok", "output": str(out_path), "size": [w, h], "step": step}, ensure_ascii=False))


# =============================================================================
# 3. RENDER — Exact Constant-Velocity 360° Living Scroll Compositor
# =============================================================================

def _dt_wrap(t: float, t_center: float, period: float) -> float:
    half = period * 0.5
    return ((t - t_center + half) % period) - half


def _chroma_key_despill(bgr: np.ndarray, low_th: float = 22.0, high_th: float = 72.0, keep_all_large: bool = False) -> np.ndarray:
    f = bgr.astype(np.float32)
    b, g, r = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    max_rb = np.maximum(r, b)
    g_excess = g - max_rb
    alpha_f = 1.0 - np.clip((g_excess - low_th) / max(high_th - low_th, 1.0), 0.0, 1.0)

    bin_m = (alpha_f > 0.35).astype(np.uint8) * 255
    num, lbls, stats, _ = cv2.connectedComponentsWithStats(bin_m, connectivity=8)
    keep = np.zeros_like(bin_m)
    if num > 1:
        if keep_all_large:
            for lbl in range(1, num):
                if stats[lbl, cv2.CC_STAT_AREA] >= 24:
                    keep[lbls == lbl] = 255
        else:
            best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            keep[lbls == best] = 255
        k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        keep = cv2.dilate(keep, k5, iterations=1)
        alpha_f *= keep.astype(np.float32) / 255.0

    g_despill = np.minimum(g, max_rb + 4.0)
    edge_mix = np.clip((g_excess - 6.0) / 30.0, 0.0, 1.0)
    g_out = g * (1.0 - edge_mix) + g_despill * edge_mix
    out_bgr = np.stack([b, g_out, r], axis=2)

    alpha_u8 = np.clip(alpha_f * 255.0, 0, 255).astype(np.uint8)
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha_er = cv2.erode(alpha_u8, k3, iterations=1)
    alpha_clean = cv2.GaussianBlur(cv2.addWeighted(alpha_u8, 0.45, alpha_er, 0.55, 0), (3, 3), 0.6)
    return np.dstack([np.clip(out_bgr, 0, 255).astype(np.uint8), alpha_clean])


def _load_micro_stage(spec: dict[str, Any], cfg_dir: Path, pano: np.ndarray) -> dict[str, Any]:
    sheet_path = _resolve_path(cfg_dir, spec["sheet"])
    img = cv2.imread(str(sheet_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(sheet_path)
    sh, sw = img.shape[:2]
    hh, hw = sh // 2, sw // 2
    quads = [img[:hh, :hw], img[:hh, hw:], img[hh:, :hw], img[hh:, hw:]]
    x0, y0, x1, y1 = [int(v) for v in spec["box"]]
    pano_h, pano_w = pano.shape[:2]
    bw, bh = x1 - x0, y1 - y0
    if not (0 <= y0 < y1 <= pano_h) or bw < 8 or bh < 8:
        raise ValueError(
            f"micro_stage `{spec.get('name', sheet_path.name)}` box {[x0, y0, x1, y1]} out of bounds "
            f"(requires 0 <= y0 < y1 <= {pano_h} and width/height >= 8)"
        )
    if x0 < 0 or x1 > pano_w:
        # Allow circular x wrap during compositing, skip phase-align reference if box exceeds [0, pano_w]
        ref_roi = None
    else:
        ref_roi = pano[y0:y1, x0:x1]

    frames = []
    align_phase = bool(spec.get("align_phase", True))
    for q in quads:
        rs = cv2.resize(q, (bw, bh), interpolation=cv2.INTER_AREA)
        if align_phase and ref_roi is not None and ref_roi.shape[:2] == (bh, bw):
            dx, dy, _ = _phase_align(ref_roi, rs, max_shift=8.0)
            rs = _shift_img(rs, dx, dy)
        frames.append(rs.astype(np.float32))

    feather = max(2, int(spec.get("feather_px", 12)))
    mask = np.ones((bh, bw), dtype=np.float32)
    f_x = min(feather, bw // 3)
    f_y = min(feather, bh // 3)
    if f_x > 1:
        rx = np.linspace(0.0, 1.0, f_x, dtype=np.float32)
        mask[:, :f_x] *= rx[None, :]
        mask[:, bw - f_x:] *= rx[::-1][None, :]
    if f_y > 1:
        ry = np.linspace(0.0, 1.0, f_y, dtype=np.float32)
        mask[:f_y, :] *= ry[:, None]
        mask[bh - f_y:, :] *= ry[::-1][:, None]

    return {
        "box": (x0, y0, x1, y1),
        "frames": frames,
        "mask": mask[:, :, None],
        "cycles": max(1, int(spec.get("cycles_per_loop", 12))),
        "offset": int(spec.get("phase_offset", 0)),
    }


def _load_2x2_green_sprite(spec: dict[str, Any], cfg_dir: Path) -> dict[str, Any]:
    sheet_path = _resolve_path(cfg_dir, spec["sheet"])
    img = cv2.imread(str(sheet_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(sheet_path)
    sh, sw = img.shape[:2]
    hh, hw = sh // 2, sw // 2
    mt = 2
    quads = [
        img[mt:hh - mt, mt:hw - mt],
        img[mt:hh - mt, hw + mt:sw - mt],
        img[hh + mt:sh - mt, mt:hw - mt],
        img[hh + mt:sh - mt, hw + mt:sw - mt],
    ]
    keyed = [_chroma_key_despill(q, keep_all_large=bool(spec.get("keep_all_large", False))) for q in quads]
    bboxes = []
    for bgra in keyed:
        ys, xs = np.where(bgra[:, :, 3] > 80)
        if len(xs) == 0:
            ys, xs = np.where(bgra[:, :, 3] > 20)
        if len(xs) == 0:
            bboxes.append((0, 0, bgra.shape[1], bgra.shape[0]))
        else:
            bboxes.append((max(0, int(xs.min()) - 2), max(0, int(ys.min()) - 2), min(bgra.shape[1], int(xs.max()) + 3), min(bgra.shape[0], int(ys.max()) + 3)))

    anchor_mode = str(spec.get("anchor_mode", "union_bottom"))
    target_h = float(spec.get("target_height", 100.0))
    frames = []

    if anchor_mode == "union_bottom":
        ux0 = min(b[0] for b in bboxes)
        uy0 = min(b[1] for b in bboxes)
        ux1 = max(b[2] for b in bboxes)
        uy1 = max(b[3] for b in bboxes)
        scale = target_h / max(float(uy1 - uy0), 1.0)
        nw = max(8, int(round((ux1 - ux0) * scale)))
        nh = max(8, int(round((uy1 - uy0) * scale)))
        for bgra in keyed:
            crop = bgra[uy0:uy1, ux0:ux1]
            rs = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)
            frames.append({"bgra": rs, "foot_x": nw * 0.5, "foot_y": float(nh - 1)})
    else:
        heights = [max(1, b[3] - b[1]) for b in bboxes]
        scale = target_h / max(float(np.median(heights)), 1.0)
        for bgra, (x0, y0, x1, y1) in zip(keyed, bboxes):
            crop = bgra[y0:y1, x0:x1]
            nw = max(8, int(round(crop.shape[1] * scale)))
            nh = max(8, int(round(crop.shape[0] * scale)))
            rs = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)
            ys, xs = np.where(rs[:, :, 3] > 90)
            y_bot = int(ys.max()) if len(ys) else nh - 1
            bot_xs = xs[ys >= y_bot - max(4, int(nh * 0.16))] if len(ys) else np.array([nw * 0.5])
            frames.append({"bgra": rs, "foot_x": float(np.median(bot_xs)), "foot_y": float(y_bot)})

    return {"spec": spec, "frames": frames}


def _composite_sprite(
    canvas: np.ndarray,
    sp: dict[str, Any],
    ax: float,
    ay: float,
    shadow_rx: int = 0,
    shadow_ry: int = 0,
    shadow_alpha: float = 0.0,
    flip_x: bool = False,
    opacity: float = 1.0,
) -> None:
    if opacity <= 0.01:
        return
    h, w = canvas.shape[:2]
    bgra = sp["bgra"]
    sh, sw = bgra.shape[:2]
    fx = sp["foot_x"]
    if flip_x:
        bgra = cv2.flip(bgra, 1)
        fx = sw - fx

    if shadow_alpha > 0.01 and shadow_rx > 2 and shadow_ry > 1:
        x_min = max(0, int(ax - shadow_rx * 2))
        x_max = min(w, int(ax + shadow_rx * 2 + 1))
        y_min = max(0, int(ay - shadow_ry * 3))
        y_max = min(h, int(ay + shadow_ry * 3 + 1))
        if x_max > x_min and y_max > y_min:
            so = np.zeros((y_max - y_min, x_max - x_min), dtype=np.float32)
            cv2.ellipse(so, (int(ax - x_min), int(ay - 2 - y_min)), (shadow_rx, shadow_ry), 0, 0, 360, shadow_alpha * opacity, -1)
            so = cv2.GaussianBlur(so, (11, 11), 3.0)[:, :, None]
            canvas[y_min:y_max, x_min:x_max] *= (1.0 - so)

    x0 = int(round(ax - fx))
    y0 = int(round(ay - sp["foot_y"]))
    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(w, x0 + sw), min(h, y0 + sh)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    sub = bgra[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0].astype(np.float32)
    a = (sub[:, :, 3:4] / 255.0) * opacity
    canvas[fy0:fy1, fx0:fx1] = canvas[fy0:fy1, fx0:fx1] * (1.0 - a) + sub[:, :, :3] * a


def _build_periodic_mist(w_total: int, band_h: int) -> np.ndarray:
    """Generate a finite horizontally seamless periodic mist ribbon in [0, 1]."""
    band_h = max(1, int(band_h))
    xs = np.linspace(0.0, TAU, w_total, endpoint=False, dtype=np.float32)
    ys = np.linspace(0.0, 1.0, band_h, dtype=np.float32)[:, None]
    env_y = np.maximum(np.sin(math.pi * ys), 0.0) ** 1.4
    wave = (
        0.45 * (0.5 + 0.5 * np.sin(xs * 2.0 + ys * 3.1))
        + 0.35 * (0.5 + 0.5 * np.sin(xs * 5.0 - ys * 4.5 + 1.1))
        + 0.20 * (0.5 + 0.5 * np.sin(xs * 9.0 + ys * 2.2 + 2.4))
    )
    return np.clip(wave * env_y, 0.0, 1.0).astype(np.float32)


def _compute_viewport_width(rcfg: dict[str, Any], h_pano: int, w_total: int) -> int:
    raw = int(rcfg.get("viewport_width", round(h_pano * 0.75)))
    if raw <= 0:
        raise ValueError(f"viewport_width must be positive, got {raw}")
    return min(w_total, raw)


def cmd_render(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    cfg, cfg_dir = _load_config(Path(args.config))
    rcfg = cfg["render"]

    pano_path = Path(args.panorama).resolve() if args.panorama else _resolve_path(cfg_dir, rcfg["panorama"])
    pano = cv2.imread(str(pano_path), cv2.IMREAD_COLOR)
    if pano is None:
        raise FileNotFoundError(pano_path)
    h_pano, w_total = pano.shape[:2]

    fps = int(rcfg.get("fps", 24))
    dur = float(rcfg.get("duration_sec", 36.0))
    out_w = int(rcfg.get("output_width", 1080))
    out_h = int(rcfg.get("output_height", 1440))
    if fps <= 0:
        raise ValueError(f"fps must be positive, got {fps}")
    if not math.isfinite(dur) or dur <= 0.0:
        raise ValueError(f"duration_sec must be finite and positive, got {dur}")
    if out_w <= 0 or out_h <= 0 or out_w % 2 != 0 or out_h % 2 != 0:
        raise ValueError(f"output_width and output_height must be positive even integers for yuv420p, got {out_w}x{out_h}")

    n_frames = max(2, int(round(fps * dur)))
    win_w = _compute_viewport_width(rcfg, h_pano, w_total)
    crf = int(rcfg.get("crf", 17))

    micro_stages = [_load_micro_stage(ms, cfg_dir, pano) for ms in rcfg.get("micro_stages", [])]
    sprites = [_load_2x2_green_sprite(sp, cfg_dir) for sp in rcfg.get("sprites", [])]
    lanterns = rcfg.get("lanterns", [])

    mist_cfg = rcfg.get("mist_band", {})
    mist_enabled = bool(mist_cfg.get("enabled", False))
    mist_y0 = max(0, min(h_pano, int(mist_cfg.get("y_top", 40))))
    mist_y1 = max(mist_y0, min(h_pano, int(mist_cfg.get("y_bottom", min(h_pano, 400)))))
    mist_opacity = float(mist_cfg.get("opacity", 0.14))
    mist_cycles = max(1, int(mist_cfg.get("drift_cycles", 1)))
    mist_h = mist_y1 - mist_y0
    mist_ribbon = _build_periodic_mist(w_total, mist_h) if (mist_enabled and mist_h > 0) else None

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{out_w}x{out_h}", "-r", str(fps),
        "-i", "-",
        *STRIP_META_FLAGS,
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    pano_f = pano.astype(np.float32)

    try:
        for i in range(n_frames):
            u = i / float(n_frames)
            t = u * dur
            cam_x = (u * w_total) % w_total
            cam_x0 = int(math.floor(cam_x))
            frac_x = cam_x - cam_x0

            slice_w = win_w + 2
            x_end = cam_x0 + slice_w
            if x_end <= w_total:
                view = pano_f[:, cam_x0:x_end].copy()
            else:
                # Handle arbitrary circular wrap even when slice_w > w_total
                idxs_v = (np.arange(slice_w) + cam_x0) % w_total
                view = pano_f[:, idxs_v].copy()

            for ms in micro_stages:
                bx0, by0, bx1, by1 = ms["box"]
                bw = bx1 - bx0
                idx = (int(u * 4 * ms["cycles"]) + ms["offset"]) % 4
                fr = ms["frames"][idx]
                m = ms["mask"]
                for wrap_off in (-w_total, 0, w_total):
                    lx0 = bx0 + wrap_off - cam_x0
                    lx1 = lx0 + bw
                    if lx1 <= 0 or lx0 >= slice_w:
                        continue
                    vx0, vx1 = max(0, lx0), min(slice_w, lx1)
                    sx0, sx1 = vx0 - lx0, vx1 - lx0
                    view[by0:by1, vx0:vx1] = view[by0:by1, vx0:vx1] * (1.0 - m[:, sx0:sx1]) + fr[:, sx0:sx1] * m[:, sx0:sx1]

            for item in sprites:
                sp_cfg = item["spec"]
                frames = item["frames"]
                cycles = max(1, int(sp_cfg.get("cycles_per_loop", 12)))
                cel = (int(u * 4 * cycles) + int(sp_cfg.get("phase_offset", 0))) % 4
                motion = str(sp_cfg.get("motion", "in_place"))
                opacity = float(sp_cfg.get("opacity", 1.0))

                if motion == "antipode_travel":
                    t_center = float(sp_cfg.get("t_center_sec", dur * 0.5))
                    t_span = max(0.5, float(sp_cfg.get("t_span_sec", dur * 0.3)))
                    tau = _dt_wrap(t, t_center, dur)
                    p = (tau + t_span * 0.5) / t_span
                    if p < -0.05 or p > 1.05:
                        continue
                    p_clamped = float(np.clip(p, 0.0, 1.0))
                    edge_fade = min(1.0, p_clamped / 0.08, (1.0 - p_clamped) / 0.08)
                    opacity *= edge_fade
                    wx = float(sp_cfg["x_start"]) + (float(sp_cfg["x_end"]) - float(sp_cfg["x_start"])) * p_clamped
                    wy = float(sp_cfg["y_base"])
                else:
                    wx = float(sp_cfg.get("x_base", 0.0))
                    wy = float(sp_cfg.get("y_base", h_pano * 0.7))

                bob_amp = float(sp_cfg.get("bob_amp_px", 0.0))
                bob_cycles = max(1, int(sp_cfg.get("bob_cycles", 6)))
                wy += bob_amp * math.sin(TAU * u * bob_cycles)

                wx_mod = wx % w_total
                for wrap_off in (-w_total, 0, w_total):
                    lx = wx_mod + wrap_off - cam_x0
                    if -250 <= lx <= slice_w + 250:
                        _composite_sprite(
                            view,
                            frames[cel],
                            ax=lx,
                            ay=wy,
                            shadow_rx=int(sp_cfg.get("shadow_rx", 0)),
                            shadow_ry=int(sp_cfg.get("shadow_ry", 0)),
                            shadow_alpha=float(sp_cfg.get("shadow_alpha", 0.0)),
                            flip_x=bool(sp_cfg.get("flip_x", False)),
                            opacity=opacity,
                        )

            for ln in lanterns:
                lx_world = float(ln["x"]) % w_total
                ly = int(ln["y"])
                rad = max(6, int(ln.get("radius", 24)))
                sway = float(ln.get("sway_amp_px", 2.5)) * math.sin(TAU * u * int(ln.get("cycles", 6)) + float(ln.get("phase", 0.0)))
                pulse = 0.08 + 0.05 * math.sin(TAU * u * int(ln.get("cycles", 6)) + float(ln.get("phase", 0.0)))
                for wrap_off in (-w_total, 0, w_total):
                    lx = int(round(lx_world + wrap_off - cam_x0 + sway))
                    if -rad <= lx <= slice_w + rad:
                        x0, x1 = max(0, lx - rad), min(slice_w, lx + rad)
                        y0, y1 = max(0, ly - rad), min(h_pano, ly + rad)
                        if x1 > x0 and y1 > y0:
                            yy, xx = np.ogrid[y0:y1, x0:x1]
                            dist2 = ((xx - lx) ** 2 + (yy - ly) ** 2) / float(rad * rad)
                            glow = np.clip(1.0 - dist2, 0.0, 1.0) ** 2 * pulse
                            view[y0:y1, x0:x1, 0] += glow * 30.0
                            view[y0:y1, x0:x1, 1] += glow * 135.0
                            view[y0:y1, x0:x1, 2] += glow * 230.0

            if mist_ribbon is not None:
                shift_px = int(round(u * w_total * mist_cycles)) % w_total
                idxs = (np.arange(slice_w) + cam_x0 + shift_px) % w_total
                m_slice = mist_ribbon[:, idxs][:, :, None] * mist_opacity
                mist_color = np.array([[[215.0, 200.0, 185.0]]], dtype=np.float32)
                view[mist_y0:mist_y1, :] = view[mist_y0:mist_y1, :] * (1.0 - m_slice) + mist_color * m_slice

            if frac_x > 1e-4:
                mat = np.array([[1.0, 0.0, -frac_x], [0.0, 1.0, 0.0]], dtype=np.float32)
                cropped = cv2.warpAffine(view, mat, (win_w, h_pano), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            else:
                cropped = view[:, :win_w]

            frame_u8 = np.clip(cropped, 0, 255).astype(np.uint8)
            frame_out = cv2.resize(frame_u8, (out_w, out_h), interpolation=cv2.INTER_AREA)
            proc.stdin.write(frame_out.tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg render exited with code {ret}")

    print(json.dumps({
        "status": "ok",
        "output": str(out_path),
        "frames": n_frames,
        "fps": fps,
        "duration_sec": dur,
        "resolution": [out_w, out_h],
        "panorama_width": w_total,
    }, ensure_ascii=False))


# =============================================================================
# 4. QA — Circular Seam & Temporal Loop Continuity Contact Sheet
# =============================================================================

def cmd_qa(args: argparse.Namespace) -> None:
    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {args.video}")
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    idxs = [0, max(0, n_frames // 3), max(0, (2 * n_frames) // 3), max(0, n_frames - 1)]
    grabbed = []
    for idx in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = cap.read()
        if not ok:
            raise RuntimeError(f"Failed reading frame {idx}")
        grabbed.append((idx, fr))
    cap.release()

    loop_mae = float(np.abs(grabbed[0][1].astype(np.float32) - grabbed[-1][1].astype(np.float32)).mean())
    tw, th = 360, int(round(360 * grabbed[0][1].shape[0] / max(1, grabbed[0][1].shape[1])))
    tiles = []
    for idx, fr in grabbed:
        t = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.putText(t, f"F{idx}", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4)
        cv2.putText(t, f"F{idx}", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
        tiles.append(t)

    wrap_mae = None
    if args.panorama:
        pano = cv2.imread(str(args.panorama), cv2.IMREAD_COLOR)
        if pano is not None:
            pw = min(180, pano.shape[1] // 2)
            wrap_view = np.hstack([pano[:, -pw:], pano[:, :pw]])
            wrap_mae = float(np.abs(pano[:, -1].astype(np.float32) - pano[:, 0].astype(np.float32)).mean())
            wt = cv2.resize(wrap_view, (tw, th), interpolation=cv2.INTER_AREA)
            cv2.line(wt, (tw // 2, 0), (tw // 2, th), (0, 255, 0), 1)
            cv2.putText(wt, f"SEAM MAE={wrap_mae:.1f}", (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
            cv2.putText(wt, f"SEAM MAE={wrap_mae:.1f}", (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            tiles.append(wt)

    strip = np.hstack(tiles)
    out_path = Path(args.out).resolve()
    _write_image(out_path, strip, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(json.dumps({
        "status": "ok",
        "output": str(out_path),
        "frames": n_frames,
        "loop_f0_vs_fend_mae": round(loop_mae, 2),
        "wrap_seam_mae": round(wrap_mae, 2) if wrap_mae is not None else None,
    }, ensure_ascii=False))


# =============================================================================
# 5. AUDIO — 48kHz 32-bit Float Spatial Camera-Locked Circular Mixer & Muxer
# =============================================================================

def _db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def _read_f32_stereo(path: Path, sr: int) -> np.ndarray:
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-af", f"aresample={sr}", "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(sr), "-ac", "2", "-"],
        capture_output=True,
        check=True,
    )
    arr = np.frombuffer(proc.stdout, dtype=np.float32)
    if arr.size == 0 or arr.size < 2:
        raise ValueError(f"Decoded empty audio stream from {path}")
    return arr.reshape(-1, 2).copy()


def _equal_power_fade(n: int, mode: str) -> np.ndarray:
    if n <= 0:
        return np.ones(0, dtype=np.float32)
    t = np.linspace(0.0, 0.5 * math.pi, n, dtype=np.float32)
    return np.sin(t) if mode == "in" else np.cos(t)


def _make_circular_bed(src: np.ndarray, target_n: int, xfade_n: int) -> np.ndarray:
    if len(src) == 0:
        raise ValueError("Cannot loop empty audio array.")
    if target_n <= 0:
        raise ValueError(f"target_n must be positive, got {target_n}")
    xfade_n = min(max(0, int(xfade_n)), target_n // 2)
    buf = src.copy()
    while len(buf) < target_n + xfade_n:
        ov = min(xfade_n, len(buf) // 3, len(src) // 3)
        if ov <= 1:
            buf = np.vstack([buf, src])
            continue
        fout = _equal_power_fade(ov, "out")[:, None]
        fin = _equal_power_fade(ov, "in")[:, None]
        buf = np.vstack([buf[:-ov], buf[-ov:] * fout + src[:ov] * fin, src[ov:]])
    body = buf[:target_n].copy()
    tail = buf[target_n:target_n + xfade_n]
    ov = min(len(tail), len(body))
    if ov > 1:
        fout = _equal_power_fade(ov, "out")[:, None]
        fin = _equal_power_fade(ov, "in")[:, None]
        body[:ov] = tail[:ov] * fout + body[:ov] * fin
    return body


def _apply_ffmpeg_af_circular(data: np.ndarray, sr: int, af: str, pad_sec: float) -> np.ndarray:
    n = len(data)
    pad = min(n // 2, max(0, int(round(pad_sec * sr))))
    padded = np.vstack([data[-pad:], data, data[:pad]]) if pad > 0 else data
    proc = subprocess.run(
        [
            "ffmpeg", "-v", "error",
            "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
            "-af", af,
            "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(sr), "-ac", "2", "-",
        ],
        input=np.ascontiguousarray(padded.astype(np.float32)).tobytes(),
        capture_output=True,
        check=True,
    )
    out = np.frombuffer(proc.stdout, dtype=np.float32).reshape(-1, 2).copy()
    return out[pad:pad + n] if pad > 0 else out


def cmd_audio(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    cfg, cfg_dir = _load_config(Path(args.config))
    acfg = cfg["audio"]
    rcfg = cfg.get("render", {})

    sr = int(acfg.get("sample_rate", 48000))
    dur = float(acfg.get("duration_sec", rcfg.get("duration_sec", 36.0)))
    if sr <= 0 or not math.isfinite(dur) or dur <= 0.0:
        raise ValueError(f"Invalid audio sample_rate ({sr}) or duration_sec ({dur})")
    n_total = int(round(dur * sr))
    pad_sec = float(acfg.get("circular_pad_sec", 2.0))
    tp_limit = float(acfg.get("true_peak_limit", 0.724436))

    out_path = Path(args.out).resolve()
    video_path = Path(args.video).resolve() if args.video else None
    wav_out_path = Path(args.wav_out).resolve() if args.wav_out else None

    # Guard against clobbering any input file (video, beds, spatial_sources) or colliding outputs
    input_paths: set[Path] = set()
    if video_path:
        input_paths.add(video_path)
    for item in (*acfg.get("beds", []), *acfg.get("spatial_sources", [])):
        input_paths.add(_resolve_path(cfg_dir, item["path"]))
    if out_path in input_paths:
        raise ValueError(f"--out cannot overwrite an input file: {out_path}")
    if wav_out_path and wav_out_path in input_paths:
        raise ValueError(f"--wav-out cannot overwrite an input file: {wav_out_path}")
    if wav_out_path and wav_out_path == out_path:
        raise ValueError(f"--wav-out and --out cannot point to the same path: {out_path}")

    # Determine panorama dimensions consistently with `render`
    pano_path = _resolve_path(cfg_dir, rcfg["panorama"]) if "panorama" in rcfg else None
    h_pano = int(cfg.get("canvas_height", 1728))
    w_total_int = int(round(float(acfg.get("panorama_width", 5572.0))))
    if pano_path and pano_path.exists():
        im = cv2.imread(str(pano_path), cv2.IMREAD_COLOR)
        if im is not None:
            h_pano, w_total_int = im.shape[:2]
    w_total = float(w_total_int)
    win_w = float(_compute_viewport_width(rcfg, h_pano, w_total_int))

    mix = np.zeros((n_total, 2), dtype=np.float32)

    for bed in acfg.get("beds", []):
        p = _resolve_path(cfg_dir, bed["path"])
        raw = _read_f32_stereo(p, sr)
        xf = int(round(float(bed.get("xfade_sec", 1.5)) * sr))
        looped = _make_circular_bed(raw, n_total, xf)
        mix += looped * _db_to_lin(float(bed.get("gain_db", -6.0)))

    t_arr = np.arange(n_total, dtype=np.float32) / float(sr)
    cam_center = ((t_arr / dur) * w_total + win_w * 0.5) % w_total
    half_w = w_total * 0.5

    for src_cfg in acfg.get("spatial_sources", []):
        p = _resolve_path(cfg_dir, src_cfg["path"])
        raw = _read_f32_stereo(p, sr)
        xf = int(round(float(src_cfg.get("xfade_sec", 1.0)) * sr))
        looped = _make_circular_bed(raw, n_total, xf)
        mono = 0.5 * (looped[:, 0] + looped[:, 1])

        x_world = float(src_cfg["x_world"]) % w_total
        falloff = max(100.0, float(src_cfg.get("falloff_px", 900.0)))
        pan_strength = float(np.clip(src_cfg.get("pan_strength", 0.82), 0.0, 0.95))
        gain = _db_to_lin(float(src_cfg.get("gain_db", -8.0)))

        dx = ((x_world - cam_center + half_w) % w_total) - half_w
        # Smooth circular antipode taper ensures exact 0 gain & 0 pan discontinuity at |dx| == half_w
        antipode_taper = (0.5 * (1.0 + np.cos(math.pi * dx / max(half_w, 1.0)))).astype(np.float32)
        dist_env = (np.exp(-0.5 * (dx / falloff) ** 2) * (antipode_taper ** 2)).astype(np.float32)
        pan = np.clip(dx / max(win_w * 0.55, 1.0), -1.0, 1.0) * antipode_taper * pan_strength
        angle = (pan + 1.0) * (0.25 * math.pi)
        l_gain = np.cos(angle) * dist_env * gain
        r_gain = np.sin(angle) * dist_env * gain
        mix[:, 0] += mono * l_gain
        mix[:, 1] += mono * r_gain

    # Latency-compensated circularly padded mastering (zero phase shift & identical limiter state at t=0 and t=dur!)
    af = f"highpass=f=32,acompressor=threshold=-18dB:ratio=2.2:attack=15:release=140:makeup=1.25,alimiter=level=disabled:limit={tp_limit:.6f}:attack=3:release=50:latency=1"
    mastered = _apply_ffmpeg_af_circular(mix, sr, af, pad_sec=pad_sec)
    peak_lin = float(np.max(np.abs(mastered))) if len(mastered) else 0.0
    seam_jump = float(np.max(np.abs(mastered[0] - mastered[-1]))) if len(mastered) > 1 else 0.0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav_path = Path(td) / "master_48k_24b.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                *STRIP_META_FLAGS,
                "-c:a", "pcm_s24le", str(wav_path),
            ],
            input=np.ascontiguousarray(mastered.astype(np.float32)).tobytes(),
            check=True,
        )
        if wav_out_path:
            wav_out_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(wav_path, wav_out_path)

        if video_path:
            _run([
                "ffmpeg", "-y", "-v", "error",
                "-i", str(video_path),
                "-i", str(wav_path),
                "-map", "0:v:0", "-map", "1:a:0",
                *STRIP_META_FLAGS,
                "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", str(sr),
                "-shortest", "-movflags", "+faststart",
                str(out_path),
            ])
        else:
            shutil.copy2(wav_path, out_path)

    print(json.dumps({
        "status": "ok",
        "output": str(out_path),
        "sample_rate": sr,
        "duration_sec": dur,
        "peak_dbfs": round(20.0 * math.log10(max(peak_lin, 1e-9)), 2),
        "loop_seam_delta": round(seam_jump, 5),
    }, ensure_ascii=False))


# =============================================================================
# 6. PACK — Multi-Platform Release Packager (2x Loop + Aspect Crops + <=5MB GIF)
# =============================================================================

def _probe_duration(media: Path) -> float:
    _require_bin("ffprobe")
    res = _run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media),
    ])
    val = float(res.stdout.strip())
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"Invalid media duration for {media}")
    return val


def cmd_pack(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    _require_bin("ffprobe")
    inp = Path(args.input).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    loops = max(1, int(args.loops))
    dur = _probe_duration(inp)

    # 1. Double-loop native master (strip input metadata to prevent accidental privacy leakage)
    mp4_3x4 = out_dir / f"01_xiaohongshu_bilibili_3x4_{loops}x.mp4"
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-stream_loop", str(loops - 1), "-i", str(inp),
        *STRIP_META_FLAGS,
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart", str(mp4_3x4),
    ])

    # 2. 9:16 vertical full-bleed center crop (Douyin / Kuaishou / Channels / Shorts)
    mp4_9x16 = out_dir / f"02_douyin_kuaishou_channels_9x16_{loops}x.mp4"
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(mp4_3x4),
        *STRIP_META_FLAGS,
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", str(mp4_9x16),
    ])

    # 3. <= 5 MB infinite-loop spotlight GIF (adaptive ladder; fail explicitly if still >5MB)
    gif_path = out_dir / "03_wechat_spotlight_loop.gif"
    gif_dur = min(float(args.gif_seconds), 8.0, dur)
    max_gif_bytes = 5_000_000
    ladder = ((480, 12), (420, 10), (360, 10), (320, 8), (280, 8), (240, 6))
    for width, fps_g in ladder:
        with tempfile.TemporaryDirectory() as td:
            pal = Path(td) / "palette.png"
            vf_base = f"fps={fps_g},scale={width}:-1:flags=lanczos"
            _run(["ffmpeg", "-y", "-v", "error", "-t", f"{gif_dur:.3f}", "-i", str(inp), "-vf", f"{vf_base},palettegen=stats_mode=diff", str(pal)])
            _run(["ffmpeg", "-y", "-v", "error", "-t", f"{gif_dur:.3f}", "-i", str(inp), "-i", str(pal), *STRIP_META_FLAGS, "-lavfi", f"{vf_base}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3", "-loop", "0", str(gif_path)])
        if gif_path.exists() and gif_path.stat().st_size <= max_gif_bytes:
            break
    if not gif_path.exists() or gif_path.stat().st_size > max_gif_bytes:
        sz = gif_path.stat().st_size if gif_path.exists() else 0
        raise RuntimeError(f"Could not compress spotlight GIF under 5MB (final size: {sz} bytes). Shorten --gif-seconds.")

    # 4. Hero cover frame PNG (safe for clips shorter than 1s; verified non-empty)
    hero_png = out_dir / "04_hero_frame.png"
    hero_ss = min(1.0, max(0.0, dur * 0.5))
    _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{hero_ss:.3f}", "-i", str(inp), *STRIP_META_FLAGS, "-frames:v", "1", str(hero_png)])
    if not hero_png.exists() or hero_png.stat().st_size == 0:
        _run(["ffmpeg", "-y", "-v", "error", "-i", str(inp), *STRIP_META_FLAGS, "-frames:v", "1", str(hero_png)])
    if not hero_png.exists() or hero_png.stat().st_size == 0:
        raise OSError(f"Failed to extract hero PNG frame to {hero_png}")

    print(json.dumps({
        "status": "ok",
        "out_dir": str(out_dir),
        "files": {
            "mp4_3x4": {"path": str(mp4_3x4), "bytes": mp4_3x4.stat().st_size},
            "mp4_9x16": {"path": str(mp4_9x16), "bytes": mp4_9x16.stat().st_size},
            "gif_wechat": {"path": str(gif_path), "bytes": gif_path.stat().st_size, "under_5mb": gif_path.stat().st_size <= max_gif_bytes},
            "hero_png": {"path": str(hero_png), "bytes": hero_png.stat().st_size},
        },
    }, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Infinite Living Scroll Studio CLI (v1.0.0) — Qioniao Film Company")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("stitch", help="Stitch overlapping spans + closing seam into 360° seamless panorama")
    p_st.add_argument("--config", required=True)
    p_st.add_argument("--out", required=True)
    p_st.set_defaults(func=cmd_stitch)

    p_gr = sub.add_parser("grid", help="Overlay coordinate grid on panorama")
    p_gr.add_argument("--image", required=True)
    p_gr.add_argument("--step", type=int, default=100)
    p_gr.add_argument("--out", required=True)
    p_gr.set_defaults(func=cmd_grid)

    p_rn = sub.add_parser("render", help="Render constant-velocity 360° circular living scroll MP4")
    p_rn.add_argument("--config", required=True)
    p_rn.add_argument("--panorama", default=None)
    p_rn.add_argument("--out", required=True)
    p_rn.set_defaults(func=cmd_render)

    p_qa = sub.add_parser("qa", help="Generate temporal loop & circular seam QA contact sheet")
    p_qa.add_argument("--video", required=True)
    p_qa.add_argument("--panorama", default=None)
    p_qa.add_argument("--out", required=True)
    p_qa.set_defaults(func=cmd_qa)

    p_au = sub.add_parser("audio", help="48kHz 32-bit float spatial camera-locked circular audio mix & mux")
    p_au.add_argument("--config", required=True)
    p_au.add_argument("--video", default=None)
    p_au.add_argument("--wav-out", default=None)
    p_au.add_argument("--out", required=True)
    p_au.set_defaults(func=cmd_audio)

    p_pk = sub.add_parser("pack", help="Package multi-platform 2x loop MP4s, <=5MB WeChat GIF & hero PNG")
    p_pk.add_argument("--input", required=True)
    p_pk.add_argument("--out-dir", required=True)
    p_pk.add_argument("--loops", type=int, default=2)
    p_pk.add_argument("--gif-seconds", type=float, default=6.0)
    p_pk.set_defaults(func=cmd_pack)
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
