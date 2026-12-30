#!/usr/bin/env python3
"""
diorama_25d_packager.py (v1.4.2) — Zero-Paid-Credit Local 2.5D Cinema Oil Diorama Animator & Packager.

Author: 陈磊 (Lei Chan) · 雀鸟电影公司 (Qioniao Film Company)
Xiaohongshu: @雀鸟
Repository: https://github.com/8nineplus-ai/qioniao-skills
License: MIT

Key capabilities:
  1) grid     Overlay 50px/100px pixel coordinate grid + run quantitative NOIR_AUDIT (mean_lum / dark_pct / border_lum).
  2) animate  Render a 1080p seamlessly looping 2.5D cinema diorama from a static painting + FX JSON:
              - Clean-plate ROI seamless patching (`phaseCorrelate` sub-pixel align + LAB match + feathered ellipse mask)
              - True 2x2 / 1xN hand-painted cel-animation sprites (`chroma_key_despill` + largest-component cleanup +
                median-height uniform scale preserving squash/stretch + bottom-18% foot-anchor + 4-6fps cel cadence +
                phase offsets + magenta cutout QA sheet export)
              - Zero-ghosting dual-phase optical advection (rivers, waterfalls, receding rails)
              - Wet-surface puddle ripples, breathing lights, curling rising steam, drifting bokeh sparkles
              - Adaptive `noir_grade` dark-key calibration + `cinema_film` finish (anti-sharp painterly softening +
                1/4 Black Pro-Mist warm halation + muted teal-indigo shadows + subtle 35mm film grain)
  3) qa       Extract start/mid/end visual QA contact strip + run NOIR_AUDIT gate.
  4) pack     Export 3s Live MP4, true-color infinite-loop WebP (<=5.8MB), <=4.9MB GIF, and hero PNG.
  5) compile  Stitch multiple clips by probed video-stream duration with 0.55s xfade + 48kHz limited stereo audio.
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


def _require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Missing required executable `{name}` in PATH.")
    return path


def _probe_duration(media: Path) -> float:
    _require_bin("ffprobe")
    for probe_args in (
        ["-select_streams", "v:0", "-show_entries", "stream=duration"],
        ["-show_entries", "format=duration"],
    ):
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", *probe_args, "-of", "default=noprint_wrappers=1:nokey=1", str(media)],
            text=True,
        ).strip()
        if out and out != "N/A":
            dur = float(out)
            if math.isfinite(dur) and dur > 0.0:
                return dur
    raise ValueError(f"Invalid media duration for {media}")


def _measure_noir_metrics(img_bgr: np.ndarray) -> dict[str, float]:
    lum = 0.114 * img_bgr[:, :, 0] + 0.587 * img_bgr[:, :, 1] + 0.299 * img_bgr[:, :, 2]
    h, w = lum.shape
    bw = max(20, min(80, w // 16))
    bh = max(20, min(80, h // 12))
    border = np.concatenate([lum[:bh, :].ravel(), lum[-bh:, :].ravel(), lum[:, :bw].ravel(), lum[:, -bw:].ravel()])
    return {
        "mean_lum": float(lum.mean()),
        "deep_black_pct": float((lum < 15.0).mean() * 100.0),
        "dark_pct": float((lum < 35.0).mean() * 100.0),
        "bright_pct": float((lum > 150.0).mean() * 100.0),
        "border_lum": float(border.mean()),
    }


def _apply_clean_plates(base_u8: np.ndarray, clean_plates: list[dict[str, Any]], cfg_dir: Path) -> np.ndarray:
    """
    Seamlessly patches localized clean-plate ROIs into the 1080p master using:
    1) Sub-pixel `cv2.phaseCorrelate` alignment
    2) LAB mean/std color matching
    3) Tight feathered ellipse/polygon masks ONLY over erased character silhouettes!
    """
    out = base_u8.copy()
    for cp in clean_plates:
        p = Path(cp["path"]).expanduser()
        if not p.is_absolute():
            p = (cfg_dir / p).resolve()
        rep = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if rep is None:
            raise FileNotFoundError(f"Cannot read clean plate ROI: {p}")
        x1, y1, x2, y2 = [int(v) for v in cp["roi_box"]]
        rw, rh = x2 - x1, y2 - y1
        orig_roi = out[y1:y2, x1:x2]
        rep_rs = cv2.resize(rep, (rw, rh), interpolation=cv2.INTER_AREA)

        # Sub-pixel phase correlation alignment
        g1 = cv2.cvtColor(orig_roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
        g2 = cv2.cvtColor(rep_rs, cv2.COLOR_BGR2GRAY).astype(np.float32)
        win = cv2.createHanningWindow((rw, rh), cv2.CV_32F)
        (dx, dy), _ = cv2.phaseCorrelate(g2 * win, g1 * win)
        M = np.array([[1.0, 0.0, float(np.clip(dx, -8.0, 8.0))], [0.0, 1.0, float(np.clip(dy, -8.0, 8.0))]], dtype=np.float32)
        rep_al = cv2.warpAffine(rep_rs, M, (rw, rh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

        # LAB color harmonization to match exact nocturnal lighting
        lab_o = cv2.cvtColor(orig_roi, cv2.COLOR_BGR2LAB).astype(np.float32)
        lab_r = cv2.cvtColor(rep_al, cv2.COLOR_BGR2LAB).astype(np.float32)
        for c in range(3):
            mo, so = lab_o[:, :, c].mean(), lab_o[:, :, c].std() + 1e-5
            mr, sr = lab_r[:, :, c].mean(), lab_r[:, :, c].std() + 1e-5
            lab_r[:, :, c] = np.clip((lab_r[:, :, c] - mr) * (so / sr) + mo, 0, 255)
        rep_col = cv2.cvtColor(lab_r.astype(np.uint8), cv2.COLOR_LAB2BGR)

        mask = np.zeros((rh, rw), dtype=np.float32)
        for ell in cp.get("ellipses", []):
            # Accepts full-1080p coords [cx, cy, rx, ry] automatically translated into ROI space!
            cx, cy, rx, ry = [int(v) for v in ell]
            cv2.ellipse(mask, (cx - x1, cy - y1), (rx, ry), 0, 0, 360, 1.0, -1)
        for poly in cp.get("polygons", []):
            pts = np.array([[pt[0] - x1, pt[1] - y1] for pt in poly], dtype=np.int32)
            cv2.fillPoly(mask, [pts], 1.0)
        if mask.max() <= 0.0:
            cv2.ellipse(mask, (rw // 2, rh // 2), (int(rw * 0.36), int(rh * 0.42)), 0, 0, 360, 1.0, -1)
        blur = int(cp.get("feather", 17))
        if blur >= 3 and blur % 2 == 1:
            mask = cv2.GaussianBlur(mask, (blur, blur), blur / 3.5)
        mask = mask[:, :, None]

        blended = np.clip(orig_roi.astype(np.float32) * (1.0 - mask) + rep_col.astype(np.float32) * mask, 0, 255).astype(np.uint8)
        out[y1:y2, x1:x2] = blended
    return out


def _chroma_key_despill(bgr: np.ndarray, bg_mode: str = "green", low_th: float = 22.0, high_th: float = 70.0) -> np.ndarray:
    """
    Studio-grade chroma-key removal + largest-component cleanup + green-spill neutralization.
    Produces crisp BGRA uint8 with ZERO green fringe or JPEG speckles.
    """
    f = bgr.astype(np.float32)
    b, g, r = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    max_rb = np.maximum(r, b)
    if bg_mode == "green":
        g_excess = g - max_rb
        alpha_f = 1.0 - np.clip((g_excess - low_th) / max(high_th - low_th, 1.0), 0.0, 1.0)
        # Keep largest connected foreground component (eliminates stray chroma specks)
        bin_m = (alpha_f > 0.35).astype(np.uint8) * 255
        num, lbls, stats, _ = cv2.connectedComponentsWithStats(bin_m, connectivity=8)
        if num > 1:
            best_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            keep = (lbls == best_lbl).astype(np.uint8) * 255
            k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            keep = cv2.dilate(keep, k5, iterations=1)
            alpha_f = alpha_f * (keep.astype(np.float32) / 255.0)
        g_despill = np.minimum(g, max_rb + 4.0)
        edge_mix = np.clip((g_excess - 6.0) / 30.0, 0.0, 1.0)
        g_out = g * (1.0 - edge_mix) + g_despill * edge_mix
        out_bgr = np.stack([b, g_out, r], axis=2)
    elif bg_mode == "white":
        lum = 0.114 * b + 0.587 * g + 0.299 * r
        sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
        alpha_f = 1.0 - np.clip((lum - 215.0) / 30.0, 0.0, 1.0) * np.clip(1.0 - sat / 35.0, 0.0, 1.0)
        out_bgr = f
    else:
        alpha_f = np.ones((bgr.shape[0], bgr.shape[1]), dtype=np.float32)
        out_bgr = f

    alpha_u8 = np.clip(alpha_f * 255.0, 0, 255).astype(np.uint8)
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha_er = cv2.erode(alpha_u8, k3, iterations=1)
    alpha_clean = cv2.GaussianBlur(cv2.addWeighted(alpha_u8, 0.45, alpha_er, 0.55, 0), (3, 3), 0.6)
    return np.dstack([np.clip(out_bgr, 0, 255).astype(np.uint8), alpha_clean])


def _extract_cel_sprites(
    sheet_path: Path,
    layout: str = "2x2",
    n_frames: int = 4,
    bg_mode: str = "green",
    target_h: float = 160.0,
    ref_char_bgr: np.ndarray | None = None,
) -> list[dict[str, Any]]:
    """
    Slice a 2x2 or 1xN sprite sheet into tightly cropped, uniformly scaled BGRA cel frames
    with measured bottom-18% foot anchors and optional LAB luminance/warmth harmonization!
    """
    img = cv2.imread(str(sheet_path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"Cannot read sprite image: {sheet_path}")
    H, W = img.shape[:2]
    cells: list[np.ndarray] = []
    if layout == "2x2":
        hh, hw = H // 2, W // 2
        cells = [img[0:hh, 0:hw], img[0:hh, hw:W], img[hh:H, 0:hw], img[hh:H, hw:W]]
    else:
        nf = max(1, n_frames)
        cw = W // nf
        cells = [img[:, i * cw:(i + 1) * cw] for i in range(nf)]

    raw_frames = []
    heights = []
    for cell in cells:
        if cell.ndim == 3 and cell.shape[2] == 4 and bg_mode == "alpha":
            bgra = cell.copy()
        else:
            bgr = cell[:, :, :3] if cell.ndim == 3 else cv2.cvtColor(cell, cv2.COLOR_GRAY2BGR)
            bgra = _chroma_key_despill(bgr, bg_mode=bg_mode)
        ys, xs = np.where(bgra[:, :, 3] > 80)
        if len(xs) > 0 and len(ys) > 0:
            x0, x1 = max(0, int(xs.min()) - 2), min(bgra.shape[1], int(xs.max()) + 3)
            y0, y1 = max(0, int(ys.min()) - 2), min(bgra.shape[0], int(ys.max()) + 3)
            crop = bgra[y0:y1, x0:x1]
        else:
            crop = bgra
        heights.append(crop.shape[0])
        raw_frames.append(crop)

    # Uniform scale by median height across all poses so real crouch/bend/step physics stay authentic!
    ref_h = float(np.median(heights)) if heights else 1.0
    scale = target_h / max(ref_h, 1.0)

    ref_lab_stats = None
    if ref_char_bgr is not None and ref_char_bgr.size > 0:
        rlab = cv2.cvtColor(ref_char_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        ref_lab_stats = (float(rlab[:, :, 0].mean()), float(rlab[:, :, 1].mean()), float(rlab[:, :, 2].mean()))

    out = []
    for crop in raw_frames:
        nw = max(8, int(round(crop.shape[1] * scale)))
        nh = max(8, int(round(crop.shape[0] * scale)))
        rs = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)

        if ref_lab_stats is not None:
            fg = rs[:, :, 3] > 128
            if fg.sum() > 20:
                lab = cv2.cvtColor(rs[:, :, :3], cv2.COLOR_BGR2LAB).astype(np.float32)
                # Gently nudge sprite mean L/a/b 45% toward reference crop to blend into dark nocturnal lighting
                for c_idx, target_m in enumerate(ref_lab_stats):
                    cur_m = float(lab[:, :, c_idx][fg].mean())
                    lab[:, :, c_idx] = np.clip(lab[:, :, c_idx] + (target_m - cur_m) * 0.45, 0, 255)
                rs[:, :, :3] = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2BGR)

        ys, xs = np.where(rs[:, :, 3] > 100)
        if len(xs) > 0 and len(ys) > 0:
            y_bot = int(ys.max())
            bot_band = xs[ys >= y_bot - max(4, int(nh * 0.18))]
            foot_x = float(np.median(bot_band)) if len(bot_band) > 0 else nw * 0.5
        else:
            y_bot = nh - 1
            foot_x = nw * 0.5
        out.append({"bgra": rs, "foot_x": foot_x, "foot_y": float(y_bot)})
    return out


def _save_magenta_cutout_qa(sprites_runtime: list[dict[str, Any]], out_path: Path) -> None:
    cells = []
    for si, sp in enumerate(sprites_runtime):
        for fi, d in enumerate(sp["frames"]):
            bgra = d["bgra"]
            rgb = bgra[:, :, :3].astype(np.float32)
            a = bgra[:, :, 3:4].astype(np.float32) / 255.0
            mag = np.full_like(rgb, (220.0, 40.0, 220.0))
            comp = np.clip(rgb * a + mag * (1.0 - a), 0, 255).astype(np.uint8)
            cell = np.full((220, 170, 3), (220, 40, 220), dtype=np.uint8)
            sc = min(150.0 / max(1, comp.shape[1]), 188.0 / max(1, comp.shape[0]))
            cr = cv2.resize(comp, (max(1, int(comp.shape[1] * sc)), max(1, int(comp.shape[0] * sc))), interpolation=cv2.INTER_AREA)
            oy = 208 - cr.shape[0]
            ox = (170 - cr.shape[1]) // 2
            cell[oy:oy + cr.shape[0], ox:ox + cr.shape[1]] = cr
            cv2.putText(cell, f"S{si+1}_F{fi+1}", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
            cells.append(cell)
    if cells:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out_path), np.hstack(cells), [int(cv2.IMWRITE_JPEG_QUALITY), 93])
        print(f"CUTOUT_QA_SAVED: {out_path}")


def _composite_anchored_sprite(
    canvas: np.ndarray,
    sp_dict: dict[str, Any],
    anchor_x: float,
    anchor_y: float,
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0),
    shadow: bool = True,
    reflection: float = 0.0,
) -> None:
    H, W = canvas.shape[:2]
    bgra = sp_dict["bgra"]
    sh, sw = bgra.shape[:2]
    if sh <= 0 or sw <= 0:
        return

    if shadow:
        sh_ov = np.zeros((H, W), dtype=np.float32)
        rx = max(6, int(sw * 0.34))
        ry = max(3, int(sw * 0.13))
        cv2.ellipse(sh_ov, (int(round(anchor_x)), int(round(anchor_y - 2))), (rx, ry), 0, 0, 360, 0.46, -1, cv2.LINE_AA)
        sh_ov = cv2.GaussianBlur(sh_ov, (15, 15), 4.2)
        canvas *= (1.0 - sh_ov[:, :, None])

    if reflection > 0.01:
        refl = cv2.flip(bgra, 0)
        rh = max(1, int(sh * 0.62))
        refl = cv2.resize(refl, (sw, rh), interpolation=cv2.INTER_AREA)
        ry0 = int(round(anchor_y - 2))
        rx0 = int(round(anchor_x - sp_dict["foot_x"]))
        x1, y1 = max(0, rx0), max(0, ry0)
        x2, y2 = min(W, rx0 + sw), min(H, ry0 + rh)
        if x2 > x1 and y2 > y1:
            sub = refl[y1 - ry0:y2 - ry0, x1 - rx0:x2 - rx0]
            grad = np.linspace(1.0, 0.0, rh, dtype=np.float32)[y1 - ry0:y2 - ry0, None]
            a = (sub[:, :, 3].astype(np.float32) / 255.0) * grad * reflection
            rgb = sub[:, :, :3].astype(np.float32)
            rgb[:, :, 0] *= tint[0]
            rgb[:, :, 1] *= tint[1]
            rgb[:, :, 2] *= tint[2]
            canvas[y1:y2, x1:x2] = canvas[y1:y2, x1:x2] * (1.0 - a[:, :, None]) + rgb * a[:, :, None]

    x0 = int(round(anchor_x - sp_dict["foot_x"]))
    y0 = int(round(anchor_y - sp_dict["foot_y"]))
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(W, x0 + sw), min(H, y0 + sh)
    if x2 <= x1 or y2 <= y1:
        return
    sub = bgra[y1 - y0:y2 - y0, x1 - x0:x2 - x0].astype(np.float32)
    a = sub[:, :, 3:4] / 255.0
    rgb = sub[:, :, :3]
    rgb[:, :, 0] *= tint[0]
    rgb[:, :, 1] *= tint[1]
    rgb[:, :, 2] *= tint[2]
    canvas[y1:y2, x1:x2] = canvas[y1:y2, x1:x2] * (1.0 - a) + rgb * a


def _apply_noir_grade(base: np.ndarray, noir_cfg: dict[str, Any] | bool) -> np.ndarray:
    """Adaptive dark-noir calibration: protects already-dark paintings, gently crushes overly bright ones."""
    if noir_cfg is False:
        return base
    nc = noir_cfg if isinstance(noir_cfg, dict) else {}
    m = _measure_noir_metrics(np.clip(base, 0, 255).astype(np.uint8))
    force = bool(nc.get("force", False))
    if not force and m["mean_lum"] <= 28.0 and m["border_lum"] <= 14.0:
        return base

    lum_excess = np.clip((m["mean_lum"] - 26.0) / 28.0, 0.0, 1.0)
    border_excess = np.clip((m["border_lum"] - 12.0) / 28.0, 0.0, 1.0)
    shadow_gamma = float(nc.get("shadow_gamma", 1.0 + 0.34 * lum_excess))
    border_crush = float(nc.get("border_crush", 0.78 * max(lum_excess, border_excess)))
    highlight_keep = float(nc.get("highlight_keep", 0.85))
    h, w = base.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    norm = np.clip(base / 255.0, 0.0, 1.0)
    lum = 0.114 * norm[:, :, 0] + 0.587 * norm[:, :, 1] + 0.299 * norm[:, :, 2]
    dark_w = np.clip((0.55 - lum) / 0.35, 0.0, 1.0)[:, :, None]
    crushed = norm ** shadow_gamma
    graded = norm * (1.0 - dark_w * highlight_keep) + crushed * (dark_w * highlight_keep)

    if border_crush > 0.01:
        r_ell = np.sqrt(((xx - w * 0.5) / (w * 0.48)) ** 2 + ((yy - h * 0.5) / (h * 0.48)) ** 2)
        edge_fade = np.clip(1.0 - np.clip((r_ell - 0.62) / 0.52, 0.0, 1.0) ** 1.6 * border_crush, 1.0 - border_crush, 1.0)
        edge_eff = edge_fade[:, :, None] * (1.0 - (1.0 - dark_w) * 0.45) + (1.0 - dark_w) * 0.45
        graded = graded * np.clip(edge_eff, 0.0, 1.0)

    return np.clip(graded * 255.0, 0.0, 255.0)


def _apply_cinema_film_finish(frame: np.ndarray, film_cfg: dict[str, Any] | bool, grain_rng: np.random.Generator) -> np.ndarray:
    """
    Signature Cinema Soft-Focus & 1/4 Black Pro-Mist Finish (kills harsh digital sharpening!):
    1) Optical micro-softening: removes brittle pixel-sharp CG edges while keeping oil brush shapes lush.
    2) Warm 1/4 Black Pro-Mist halation: subtle warm red-amber optical bleed around lamps & neon.
    3) Damp cinema emerald-indigo shadow tint + organic 35mm film grain.
    """
    if film_cfg is False:
        return frame
    fc = film_cfg if isinstance(film_cfg, dict) else {}
    soften_mix = float(fc.get("soften", 0.46))       # Kills brittle digital sharpening!
    halation = float(fc.get("halation", 0.34))       # Warm 1/4 Black Pro-Mist light aura
    grain_sigma = float(fc.get("grain", 3.6))        # Subtle 35mm film grain
    teal_shadows = float(fc.get("teal_shadows", 0.14))

    out = frame
    # 1) Soft optical lens diffusion (eliminates overly sharp digital edges!)
    if soften_mix > 0.01:
        soft = cv2.GaussianBlur(out, (0, 0), 1.05)
        out = out * (1.0 - soften_mix) + soft * soften_mix

    # 2) 1/4 Black Pro-Mist warm cinema halation around lights
    lum = 0.114 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.299 * out[:, :, 2]
    if halation > 0.01:
        hi = np.clip((lum - 110.0) / 120.0, 0.0, 1.0)[:, :, None] ** 1.4
        halo_tight = cv2.GaussianBlur(out * hi, (0, 0), 10.0)
        halo_wide = cv2.GaussianBlur(out * hi, (0, 0), 28.0)
        # Warm red/amber shift on wide cinema halation (authentic celluloid antihalation layer!)
        halo_wide[:, :, 2] *= 1.22
        halo_wide[:, :, 1] *= 0.96
        halo_wide[:, :, 0] *= 0.78
        out = out + halo_tight * (halation * 0.65) + halo_wide * (halation * 0.55)

    # 3) Subtle damp nocturnal emerald-indigo shadow lift (rich cinema film floor instead of dry pure digital black)
    if teal_shadows > 0.01:
        sh_w = np.clip((55.0 - lum) / 55.0, 0.0, 1.0)[:, :, None] * np.clip((lum - 4.0) / 14.0, 0.0, 1.0)[:, :, None]
        out = out + sh_w * np.array([[[14.0, 10.0, 2.0]]], dtype=np.float32) * teal_shadows

    # 4) Fine organic 35mm luminance grain (stronger in mid-shadows, invisible in pure pitch black)
    if grain_sigma > 0.01:
        gh, gw = out.shape[:2]
        # Half-res upsampled grain feels like real 35mm film stock, not digital pixel noise!
        g_small = grain_rng.normal(0.0, grain_sigma, (gh // 2, gw // 2)).astype(np.float32)
        g_full = cv2.resize(g_small, (gw, gh), interpolation=cv2.INTER_LINEAR)
        g_mask = np.clip((lum - 6.0) / 22.0, 0.0, 1.0)
        out = out + (g_full * g_mask)[:, :, None]

    return np.clip(out, 0.0, 255.0)


def _build_clean_flow_bg(base: np.ndarray, flow_cfg: dict[str, Any]) -> np.ndarray:
    bg = base.copy()
    ext = flow_cfg.get("anti_ghost_extend")
    if not ext:
        return bg
    h, w = bg.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    step_dx = float(ext.get("shift_dx", 72.0))
    step_dy = float(ext.get("shift_dy", -40.0))
    steps = max(1, int(ext.get("steps", 2)))
    zone_poly = ext.get("occluded_polygon")
    if not zone_poly:
        return bg
    zone_mask = np.zeros((h, w), dtype=np.float32)
    cv2.fillPoly(zone_mask, [np.array(zone_poly, dtype=np.int32)], 1.0)
    feather = int(ext.get("feather", 15))
    if feather >= 3 and feather % 2 == 1:
        zone_mask = cv2.GaussianBlur(zone_mask, (feather, feather), feather / 3.5)
    zone_mask = zone_mask[:, :, None]

    acc = bg.copy()
    for k in range(steps, 0, -1):
        sx = np.clip(xx + k * step_dx, 0, w - 1)
        sy = np.clip(yy + k * step_dy, 0, h - 1)
        shifted = cv2.remap(base, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        acc = acc * (1.0 - zone_mask) + shifted * zone_mask
    return acc


def cmd_grid(args: argparse.Namespace) -> None:
    img = cv2.imread(str(Path(args.image).expanduser().resolve()), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Cannot read image: {args.image}")
    img = cv2.resize(img, (1920, 1080), interpolation=cv2.INTER_LANCZOS4)
    m = _measure_noir_metrics(img)
    verdict = "NOIR_OK" if (m["mean_lum"] <= 44.0 and m["dark_pct"] >= 55.0 and m["border_lum"] <= 20.0) else "WARN_TOO_BRIGHT"
    print(
        f"NOIR_AUDIT [{verdict}]: mean_lum={m['mean_lum']:.1f} (target 18-38) | "
        f"dark(<35)={m['dark_pct']:.1f}% (target >=62%) | deep_black(<15)={m['deep_black_pct']:.1f}% | "
        f"bright(>150)={m['bright_pct']:.1f}% | border_lum={m['border_lum']:.1f} (target <=16)"
    )
    step = max(20, int(args.step))
    x1, y1, x2, y2 = 0, 0, 1920, 1080
    if args.crop:
        parts = [int(v.strip()) for v in args.crop.split(",")]
        if len(parts) != 4:
            raise ValueError("--crop must be x1,y1,x2,y2")
        x1, y1, x2, y2 = max(0, parts[0]), max(0, parts[1]), min(1920, parts[2]), min(1080, parts[3])

    view = img[y1:y2, x1:x2].copy()
    vh, vw = view.shape[:2]
    for gx in range((x1 // step) * step, x2, step):
        lx = gx - x1
        if 0 <= lx < vw:
            major = (gx % (step * 2) == 0)
            col = (0, 235, 255) if major else (0, 150, 180)
            cv2.line(view, (lx, 0), (lx, vh), col, 1)
            if major:
                cv2.putText(view, str(gx), (lx + 3, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
    for gy in range((y1 // step) * step, y2, step):
        ly = gy - y1
        if 0 <= ly < vh:
            major = (gy % (step * 2) == 0)
            col = (0, 235, 255) if major else (0, 150, 180)
            cv2.line(view, (0, ly), (vw, ly), col, 1)
            if major:
                cv2.putText(view, str(gy), (4, max(16, ly - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)

    out = Path(args.out).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(out), view, [int(cv2.IMWRITE_JPEG_QUALITY), 92]):
        raise IOError(f"Failed writing grid image {out}")
    print(f"GRID_SAVED: {out} ({vw}x{vh}, step={step}px)")


def cmd_qa(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    _require_bin("ffprobe")
    src = Path(args.input).expanduser().resolve()
    dur = _probe_duration(src)
    crop_box = None
    if args.crop:
        parts = [int(v.strip()) for v in args.crop.split(",")]
        if len(parts) != 4:
            raise ValueError("--crop must be x1,y1,x2,y2")
        crop_box = tuple(parts)

    stamps = [min(0.4, dur * 0.08), dur * 0.5, max(0.0, dur - 0.15)]
    labels = ["START", "MID", "END"]
    panels = []
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for idx, (ts, lab) in enumerate(zip(stamps, labels)):
            fp = tdp / f"q_{idx}.png"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.3f}", "-i", str(src), "-frames:v", "1", str(fp)], check=True)
            if not fp.exists() or fp.stat().st_size == 0:
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-frames:v", "1", str(fp)], check=True)
            im = cv2.imread(str(fp), cv2.IMREAD_COLOR)
            if im is None:
                raise RuntimeError(f"Failed decoding QA frame at {ts:.3f}s")
            if idx == 1:
                m = _measure_noir_metrics(im)
                verdict = "NOIR_OK" if (m["mean_lum"] <= 44.0 and m["dark_pct"] >= 55.0 and m["border_lum"] <= 20.0) else "WARN_TOO_BRIGHT"
                print(
                    f"QA_NOIR_AUDIT [{verdict}]: mean_lum={m['mean_lum']:.1f} | "
                    f"dark(<35)={m['dark_pct']:.1f}% | deep_black(<15)={m['deep_black_pct']:.1f}% | "
                    f"bright(>150)={m['bright_pct']:.1f}% | border_lum={m['border_lum']:.1f}"
                )
            if crop_box:
                x1, y1, x2, y2 = crop_box
                im = im[max(0, y1):min(im.shape[0], y2), max(0, x1):min(im.shape[1], x2)].copy()
            else:
                im = cv2.resize(im, (640, 360), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{lab} ({ts:.2f}s)", (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2, cv2.LINE_AA)
            panels.append(im)

    strip = np.hstack(panels)
    out = Path(args.out).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(out), strip, [int(cv2.IMWRITE_JPEG_QUALITY), 92]):
        raise IOError(f"Failed writing QA strip {out}")
    print(f"QA_STRIP_SAVED: {out} ({strip.shape[1]}x{strip.shape[0]})")


def cmd_animate(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    img_path = Path(args.image).expanduser().resolve()
    out_mp4 = Path(args.out).expanduser().resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    cfg: dict[str, Any] = {}
    cfg_dir = img_path.parent
    if args.config:
        cfg_path = Path(args.config).expanduser().resolve()
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg_dir = cfg_path.parent

    fps = int(cfg.get("fps", args.fps))
    duration = float(cfg.get("duration", args.duration))
    if fps < 1:
        raise ValueError(f"--fps must be >= 1, got {fps}")
    if duration <= 0.0:
        raise ValueError(f"--duration must be > 0, got {duration}")
    n_frames = max(1, int(round(fps * duration)))

    raw = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    if raw is None:
        raise FileNotFoundError(f"Cannot read image: {img_path}")
    raw = cv2.resize(raw, (1920, 1080), interpolation=cv2.INTER_LANCZOS4)

    # Apply optional sub-pixel Clean Plates BEFORE animating sprites (ZERO ghosting!)
    if cfg.get("clean_plates"):
        raw = _apply_clean_plates(raw, cfg["clean_plates"], cfg_dir)

    gamma = float(cfg.get("gamma", 1.04))
    base = np.clip(((raw.astype(np.float32) / 255.0) ** gamma) * 255.0, 0, 255)
    if cfg.get("noir_grade", True):
        base = _apply_noir_grade(base, cfg.get("noir_grade", True))
    h, w = base.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    vig_strength = float(cfg.get("vignette", 0.22))
    dist = np.sqrt(((xx - w * 0.5) / (w * 0.56)) ** 2 + ((yy - h * 0.5) / (h * 0.56)) ** 2)
    vig = np.clip(1.0 - np.clip((dist - 0.68) * (vig_strength * 1.6), 0.0, vig_strength), 1.0 - vig_strength, 1.0)[:, :, None]

    # 1) Precompute optical flows
    flows = []
    for fcfg in cfg.get("flows", []):
        m = np.zeros((h, w), dtype=np.float32)
        for poly in fcfg.get("polygons", []):
            cv2.fillPoly(m, [np.array(poly, dtype=np.int32)], 1.0)
        blur = int(fcfg.get("blur", 11))
        if blur >= 3 and blur % 2 == 1:
            m = cv2.GaussianBlur(m, (blur, blur), blur / 3.0)
        ang = math.radians(float(fcfg.get("angle_deg", 0.0)))
        raw_cycles = max(1, int(round(float(fcfg.get("cycles_per_sec", 0.65)) * duration)))
        flows.append({
            "mask": m[:, :, None],
            "bg": _build_clean_flow_bg(base, fcfg),
            "dx": math.cos(ang),
            "dy": math.sin(ang),
            "total_cycles": float(raw_cycles),
            "travel": float(fcfg.get("travel_px", 75.0)),
        })

    # 2) Precompute water/puddle ripple mask
    ripple_mask = None
    if cfg.get("ripples"):
        rm = np.zeros((h, w), dtype=np.float32)
        for poly in cfg["ripples"].get("polygons", []):
            cv2.fillPoly(rm, [np.array(poly, dtype=np.int32)], 1.0)
        ripple_mask = cv2.GaussianBlur(rm, (21, 21), 6.0)[:, :, None]

    # 3) Precompute breathing localized light pools
    lights = []
    for lcfg in cfg.get("lights", []):
        lx, ly = float(lcfg["x"]), float(lcfg["y"])
        rad = max(1.0, float(lcfg.get("radius", 90.0)))
        bgr = np.array([[[float(lcfg.get("b", 80)), float(lcfg.get("g", 165)), float(lcfg.get("r", 240))]]], dtype=np.float32)
        lm = np.exp(-((xx - lx) ** 2 + (yy - ly) ** 2) / (2.0 * rad ** 2))[:, :, None]
        lights.append({
            "mask": lm,
            "bgr": bgr,
            "base_gain": float(lcfg.get("base", 0.14)),
            "amp": float(lcfg.get("amp", 0.08)),
            "cycles": float(max(1, int(round(float(lcfg.get("freq", 3.0)) * duration / (2.0 * math.pi))))),
            "phase": float(lcfg.get("phase", 0.0)),
        })

    # 4) Preload 2x2 / 1xN studio cel-animation sprites (with optional ref_char LAB match & magenta QA!)
    sprites_runtime = []
    for scfg in cfg.get("sprites", []):
        sp_path = Path(scfg["path"]).expanduser()
        if not sp_path.is_absolute():
            sp_path = (cfg_dir / sp_path).resolve()
        ref_char_bgr = None
        if scfg.get("ref_char"):
            rp = Path(scfg["ref_char"]).expanduser()
            if not rp.is_absolute():
                rp = (cfg_dir / rp).resolve()
            ref_char_bgr = cv2.imread(str(rp), cv2.IMREAD_COLOR)
        frames_list = _extract_cel_sprites(
            sp_path,
            layout=str(scfg.get("layout", "2x2")),
            n_frames=int(scfg.get("frames", 4)),
            bg_mode=str(scfg.get("bg_mode", "green")),
            target_h=float(scfg.get("height", 160)),
            ref_char_bgr=ref_char_bgr,
        )
        t_col = scfg.get("tint", [1.0, 1.0, 1.0])
        sprites_runtime.append({
            "frames": frames_list,
            "x0": float(scfg["x0"]),
            "y0": float(scfg["y0"]),
            "x1": float(scfg.get("x1", scfg["x0"])),
            "y1": float(scfg.get("y1", scfg["y0"])),
            "tint": (float(t_col[0]), float(t_col[1]), float(t_col[2])),
            "shadow": bool(scfg.get("shadow", True)),
            "reflection": float(scfg.get("reflection", 0.0)),
            "cel_fps": float(scfg.get("cel_fps", 5.0)),
            "frame_offset": int(scfg.get("frame_offset", 0)),
            "loop_motion": str(scfg.get("loop_motion", "cycle")),  # cycle (in-place cel) | pingpong | walk_pause
            "move_end_u": float(scfg.get("move_end_u", 1.0)),
            "rest_frame": int(scfg.get("rest_frame", len(frames_list) - 1)),
        })

    if sprites_runtime and cfg.get("cutout_qa_out"):
        qa_p = Path(cfg["cutout_qa_out"]).expanduser()
        if not qa_p.is_absolute():
            qa_p = (cfg_dir / qa_p).resolve()
        _save_magenta_cutout_qa(sprites_runtime, qa_p)

    steams = cfg.get("steam", [])
    sparkles_cfg = cfg.get("sparkles", [])
    weather = cfg.get("weather", "rain")
    rng = np.random.default_rng(int(cfg.get("seed", 2026)))
    n_parts = int(cfg.get("particles", 120 if weather == "rain" else (95 if weather == "snow" else 36)))
    p_x = rng.uniform(0, w, n_parts)
    p_y = rng.uniform(0, h, n_parts)
    p_spd = rng.integers(1, 4, n_parts)
    p_sz = rng.integers(1, 4, n_parts)

    cam_zoom = float(cfg.get("camera_zoom", 0.025))
    cam_pan_x = float(cfg.get("camera_pan_x", 22.0))
    cam_pan_y = float(cfg.get("camera_pan_y", 8.0))
    film_cfg = cfg.get("cinema_film", True)

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for idx in range(n_frames):
            u = idx / float(n_frames)
            t = idx / float(fps)
            frame = base.copy()

            # 1) Dual-phase seamless optical advection
            for fl in flows:
                p1 = (u * fl["total_cycles"]) % 1.0
                p2 = (u * fl["total_cycles"] + 0.5) % 1.0
                w1, w2 = math.sin(p1 * math.pi), math.sin(p2 * math.pi)
                ws = w1 + w2 + 1e-6
                w1 /= ws
                w2 /= ws
                a1 = cv2.remap(
                    fl["bg"],
                    np.clip(xx - fl["dx"] * p1 * fl["travel"], 0, w - 1),
                    np.clip(yy - fl["dy"] * p1 * fl["travel"], 0, h - 1),
                    cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE,
                )
                a2 = cv2.remap(
                    fl["bg"],
                    np.clip(xx - fl["dx"] * p2 * fl["travel"], 0, w - 1),
                    np.clip(yy - fl["dy"] * p2 * fl["travel"], 0, h - 1),
                    cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE,
                )
                frame = frame * (1.0 - fl["mask"]) + (a1 * w1 + a2 * w2) * fl["mask"]

            # 2) Wet-puddle / river ripples
            if ripple_mask is not None:
                rx = np.sin(yy * 0.055 - u * 2.0 * math.pi * 3.0) * 1.8
                ry = np.cos(xx * 0.045 - u * 2.0 * math.pi * 2.0) * 1.2
                warped = cv2.remap(frame, np.clip(xx + rx, 0, w - 1), np.clip(yy + ry, 0, h - 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                frame = frame * (1.0 - ripple_mask) + warped * ripple_mask

            # 3) Breathing localized light pools
            for lt in lights:
                gain = lt["base_gain"] + lt["amp"] * math.sin(u * 2.0 * math.pi * lt["cycles"] + lt["phase"])
                frame += lt["mask"] * lt["bgr"] * max(0.0, gain)

            # 4) Grounded 2x2 / 1xN hand-painted cel sprites (4-6fps studio cadence + phase offset!)
            for sp in sprites_runtime:
                nf = len(sp["frames"])
                cel_step = int(math.floor(t * sp["cel_fps"])) + sp["frame_offset"]
                mode = sp["loop_motion"]
                if mode == "walk_pause":
                    end_u = max(0.05, min(1.0, sp["move_end_u"]))
                    if u <= end_u:
                        lu = u / end_u
                        s = lu * lu * (3.0 - 2.0 * lu)
                        px = sp["x0"] + (sp["x1"] - sp["x0"]) * s
                        py = sp["y0"] + (sp["y1"] - sp["y0"]) * s
                        f_idx = cel_step % max(1, nf - 1 if end_u < 0.99 and nf > 1 else nf)
                    else:
                        px, py = sp["x1"], sp["y1"]
                        f_idx = min(sp["rest_frame"], nf - 1)
                elif mode == "pingpong":
                    s = 0.5 - 0.5 * math.cos(u * 2.0 * math.pi)
                    px = sp["x0"] + (sp["x1"] - sp["x0"]) * s
                    py = sp["y0"] + (sp["y1"] - sp["y0"]) * s
                    f_idx = cel_step % nf
                else:
                    # Pure in-place cel cycle (or subtle loop drift) — exact seamless 4-frame cel animation!
                    s = 0.5 - 0.5 * math.cos(u * 2.0 * math.pi)
                    px = sp["x0"] + (sp["x1"] - sp["x0"]) * s
                    py = sp["y0"] + (sp["y1"] - sp["y0"]) * s
                    f_idx = cel_step % nf
                _composite_anchored_sprite(frame, sp["frames"][f_idx], px, py, sp["tint"], sp["shadow"], sp["reflection"])

            # 5) Curling rising steam
            if steams:
                st_ov = np.zeros_like(frame)
                for sc in steams:
                    sx0, sy0 = float(sc["x"]), float(sc["y"])
                    rise = float(sc.get("rise_px", 95.0))
                    sway = float(sc.get("sway_px", 14.0))
                    puffs = int(sc.get("puffs", 7))
                    alpha_g = float(sc.get("opacity", 0.16))
                    for si in range(puffs):
                        cyc = (u * 2.0 + si / float(puffs)) % 1.0
                        sx = int(sx0 + math.sin(cyc * 2.0 * math.pi + si * 1.1) * sway)
                        sy = int(sy0 - cyc * rise)
                        rad = int(5 + 14 * math.sin(cyc * math.pi))
                        cv2.circle(st_ov, (sx, sy), max(1, rad), (218, 226, 236), -1, cv2.LINE_AA)
                    st_blur = cv2.GaussianBlur(st_ov, (23, 23), 7.0)
                    frame = np.clip(frame + st_blur * alpha_g, 0, 255)
                    st_ov.fill(0)

            # 6) Drifting bokeh sparkles
            if sparkles_cfg:
                sp_ov = np.zeros_like(frame)
                for sk in sparkles_cfg:
                    x1s, y1s, x2s, y2s = sk["box"]
                    cnt = int(sk.get("count", 12))
                    col = tuple(int(c) for c in sk.get("bgr", [225, 235, 255]))
                    gain = float(sk.get("opacity", 0.45))
                    for ki in range(cnt):
                        ang = u * 2.0 * math.pi + ki * 1.73
                        kx = int(x1s + ((ki * 73 + int(math.sin(ang) * 35)) % max(1, x2s - x1s)))
                        ky = int(y1s + ((ki * 53 + int(math.cos(ang * 0.5) * 22)) % max(1, y2s - y1s)))
                        tw = max(0.0, math.sin(u * 2.0 * math.pi * 2.0 + ki * 2.1))
                        if tw > 0.25:
                            cv2.circle(sp_ov, (kx, ky), int(2 + 3 * tw), col, -1, cv2.LINE_AA)
                    sp_ov = cv2.GaussianBlur(sp_ov, (7, 7), 2.0)
                    frame = np.clip(frame + sp_ov * gain, 0, 255)
                    sp_ov.fill(0)

            # 7) Loop-periodic atmospheric rain / snow / motes
            if weather != "none":
                ov = np.zeros_like(frame)
                for pi in range(n_parts):
                    cy = int(p_spd[pi])
                    if weather == "rain":
                        x0 = int((p_x[pi] - u * w * 0.5 * cy) % w)
                        y0 = int((p_y[pi] + u * h * (cy + 2)) % h)
                        cv2.line(ov, (x0, y0), (x0 - 4, y0 + 18), (195, 215, 225), 1, cv2.LINE_AA)
                    elif weather == "snow":
                        x0 = int((p_x[pi] + math.sin(u * 2.0 * math.pi * cy + pi) * 24.0 - u * w * 0.1 * cy) % w)
                        y0 = int((p_y[pi] + u * h * cy) % h)
                        cv2.circle(ov, (x0, y0), int(p_sz[pi]), (228, 236, 245), -1, cv2.LINE_AA)
                    elif weather == "motes":
                        x0 = int((p_x[pi] + math.sin(u * 2.0 * math.pi + pi) * 20.0) % w)
                        y0 = int((p_y[pi] + math.cos(u * 2.0 * math.pi + pi * 1.3) * 14.0) % h)
                        cv2.circle(ov, (x0, y0), int(p_sz[pi]), (180, 220, 245), -1, cv2.LINE_AA)
                if weather == "snow":
                    ov = cv2.GaussianBlur(ov, (3, 3), 0.9)
                    frame = np.clip(frame + ov * 0.45, 0, 255)
                elif weather == "rain":
                    frame = np.clip(frame + ov * 0.15, 0, 255)
                else:
                    ov = cv2.GaussianBlur(ov, (5, 5), 1.4)
                    frame = np.clip(frame + ov * 0.42, 0, 255)

            # 8) Loop-seamless 2.5D camera drift
            zoom = 1.02 + cam_zoom * (0.5 - 0.5 * math.cos(u * 2.0 * math.pi))
            px = math.sin(u * 2.0 * math.pi) * (cam_pan_x * 0.5)
            py = (0.5 - 0.5 * math.cos(u * 2.0 * math.pi)) * (-cam_pan_y)
            M = np.array([[zoom, 0, w * 0.5 * (1.0 - zoom) + px], [0, zoom, h * 0.5 * (1.0 - zoom) + py]], dtype=np.float32)
            frame = cv2.warpAffine(frame, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

            # 9) Cinema Soft-Focus + 1/4 Black Pro-Mist Halation + 35mm Film Grain + Vignette!
            frame = _apply_cinema_film_finish(frame, film_cfg, rng)
            frame = np.clip(frame * vig, 0, 255).astype(np.uint8)
            out_f = tdp / f"f_{idx + 1:04d}.png"
            if not cv2.imwrite(str(out_f), frame):
                raise IOError(f"cv2.imwrite failed writing temporary frame {out_f}")

        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tdp / "f_%04d.png")]
        if args.audio:
            aud = Path(args.audio).expanduser().resolve()
            fade_in_d = min(0.6, duration * 0.2)
            fade_out_d = min(0.8, duration * 0.25)
            cmd += [
                "-stream_loop", "-1", "-i", str(aud),
                "-filter_complex",
                (
                    f"[1:a]aresample=48000,atrim=0:{duration:.3f},"
                    f"afade=t=in:st=0:d={fade_in_d:.3f},"
                    f"afade=t=out:st={max(0.0, duration - fade_out_d):.3f}:d={fade_out_d:.3f},"
                    f"aresample=192000,alimiter=limit=0.72:attack=2:release=45:latency=1:level=disabled,aresample=48000[aout]"
                ),
                "-map", "0:v:0", "-map", "[aout]",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            ]
        else:
            cmd += ["-an"]
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)]
        subprocess.run(cmd, check=True)
    print(f"ANIMATED: {out_mp4} ({out_mp4.stat().st_size / (1024 * 1024):.2f} MB)")


def _pack_single_mp4(src: Path, stem: str, out_dir: Path, max_webp_mb: float, max_gif_mb: float) -> None:
    dur = _probe_duration(src)
    hero_png = out_dir / f"{stem}_1080p.png"
    hero_ts = min(2.5, max(0.0, dur * 0.45))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{hero_ts:.3f}", "-i", str(src), "-frames:v", "1", str(hero_png)], check=True)
    if not hero_png.exists() or hero_png.stat().st_size == 0:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-frames:v", "1", str(hero_png)], check=True)
    if not hero_png.exists() or hero_png.stat().st_size == 0:
        raise RuntimeError(f"Failed to extract hero PNG from {src}")

    live_mp4 = out_dir / f"{stem}_3s_live.mp4"
    live_dur = min(3.0, dur)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-t", f"{live_dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(live_mp4),
        ],
        check=True,
    )

    webp_out = out_dir / f"{stem}.webp"
    img2webp_bin = shutil.which("img2webp")
    webp_ok = False
    for (w, fps, q) in [(960, 15, 78), (960, 14, 68), (854, 14, 64), (800, 12, 58)]:
        if img2webp_bin:
            with tempfile.TemporaryDirectory() as td:
                tdp = Path(td)
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-an", "-vf", f"fps={fps},scale={w}:-2:flags=lanczos", str(tdp / "f_%04d.png")],
                    check=True,
                )
                frames = sorted(tdp.glob("f_*.png"))
                dur_ms = int(round(1000.0 / fps))
                tmp_webp = tdp / "out.webp"
                cfg_lines = ["-loop 0", f"-d {dur_ms}", "-lossy", f"-q {q}", "-m 4"]
                cfg_lines.extend(f.name for f in frames)
                cfg_lines.append("-o out.webp")
                cfg_file = tdp / "img2webp.cfg"
                cfg_file.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
                subprocess.run([img2webp_bin, str(cfg_file)], cwd=str(tdp), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                shutil.move(str(tmp_webp), str(webp_out))
        else:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-an",
                    "-vf", f"fps={fps},scale={w}:-2:flags=lanczos",
                    "-c:v", "libwebp_anim", "-lossless", "0", "-q:v", str(q), "-loop", "0", str(webp_out),
                ],
                check=True,
            )
        if webp_out.stat().st_size / (1024 * 1024) <= max_webp_mb:
            webp_ok = True
            break

    gif_out = out_dir / f"{stem}.gif"
    gif_ok = False
    for (w, fps, colors) in [(540, 14, 160), (480, 12, 128), (440, 11, 112), (400, 10, 96)]:
        vf = f"fps={fps},scale={w}:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors={colors}:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-an", "-vf", vf, "-loop", "0", str(gif_out)], check=True)
        if gif_out.stat().st_size / (1024 * 1024) <= max_gif_mb:
            gif_ok = True
            break

    w_mb = webp_out.stat().st_size / (1024 * 1024)
    g_mb = gif_out.stat().st_size / (1024 * 1024)
    l_mb = live_mp4.stat().st_size / (1024 * 1024)
    status = "PACKED" if (webp_ok and gif_ok) else "WARN_OVER_BUDGET"
    print(f"{status} {stem}: WebP={w_mb:.2f}MB (ok={webp_ok}) | GIF={g_mb:.2f}MB (ok={gif_ok}) | Live={l_mb:.2f}MB")


def cmd_pack(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    _require_bin("ffprobe")
    inp = Path(args.input).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = sorted(inp.glob("*.mp4")) if inp.is_dir() else [inp]
    targets = [p for p in targets if not p.stem.endswith("_3s_live")]
    if not targets:
        raise FileNotFoundError(f"No source MP4 files found at {inp}")

    raw_stems = [p.stem[:-6] if p.stem.endswith("_1080p") else p.stem for p in targets]
    counts: dict[str, int] = {}
    for s in raw_stems:
        counts[s] = counts.get(s, 0) + 1
    used_stems: set[str] = set()
    for mp4, short_stem in zip(targets, raw_stems):
        cand = mp4.stem if counts[short_stem] > 1 else short_stem
        safe_stem = cand
        n = 2
        while safe_stem in used_stems:
            safe_stem = f"{cand}_{n}"
            n += 1
        used_stems.add(safe_stem)
        _pack_single_mp4(mp4, safe_stem, out_dir, args.max_webp_mb, args.max_gif_mb)


def cmd_compile(args: argparse.Namespace) -> None:
    _require_bin("ffmpeg")
    _require_bin("ffprobe")
    clips = [Path(p).expanduser().resolve() for p in args.inputs]
    if len(clips) < 2:
        raise ValueError("Need at least 2 clips for `compile`.")
    out_mp4 = Path(args.out).expanduser().resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    fade_d = float(args.fade)
    if fade_d <= 0.0:
        raise ValueError(f"--fade must be > 0, got {fade_d}")

    probed = [_probe_duration(c) for c in clips]
    if args.clip_duration is not None:
        if args.clip_duration <= fade_d:
            raise ValueError(f"--clip-duration ({args.clip_duration}s) must exceed --fade ({fade_d}s)")
        durs = [min(d, float(args.clip_duration)) for d in probed]
    else:
        durs = probed

    if min(durs) <= fade_d:
        raise ValueError(f"Shortest clip duration ({min(durs):.2f}s) must exceed --fade ({fade_d:.2f}s)")

    total_dur = sum(durs) - fade_d * (len(durs) - 1)
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for c in clips:
        cmd += ["-i", str(c)]
    if args.audio:
        cmd += ["-stream_loop", "-1", "-i", str(Path(args.audio).expanduser().resolve())]

    fc = [
        f"[{i}:v]trim=duration={durs[i]:.6f},setpts=PTS-STARTPTS,fps=30,scale=1920:1080,format=yuv420p,settb=AVTB[v{i}]"
        for i in range(len(clips))
    ]
    prev = "v0"
    acc = durs[0]
    for i in range(1, len(clips)):
        offset = round(acc - fade_d, 4)
        nxt = f"xf{i}" if i < len(clips) - 1 else "vout_raw"
        fc.append(f"[{prev}][v{i}]xfade=transition=fade:duration={fade_d}:offset={offset}[{nxt}]")
        prev = nxt
        acc = offset + durs[i]

    fade_in_v = min(0.6, total_dur * 0.15)
    fade_out_v = min(0.9, total_dur * 0.2)
    fc.append(f"[vout_raw]fade=t=in:st=0:d={fade_in_v:.3f},fade=t=out:st={max(0.0, total_dur - fade_out_v):.3f}:d={fade_out_v:.3f}[vout]")

    maps = ["-map", "[vout]"]
    audio_opts: list[str] = ["-an"]
    if args.audio:
        aidx = len(clips)
        fade_in_a = min(0.8, total_dur * 0.15)
        fade_out_a = min(1.2, total_dur * 0.2)
        fc.append(
            f"anullsrc=r=48000:cl=stereo:d={total_dur:.4f}[bed];"
            f"[{aidx}:a]aresample=48000,atrim=0:{total_dur:.4f},"
            f"afade=t=in:st=0:d={fade_in_a:.3f},afade=t=out:st={max(0.0, total_dur - fade_out_a):.3f}:d={fade_out_a:.3f}[mus];"
            f"[bed][mus]amix=inputs=2:duration=first:normalize=0,"
            f"aresample=192000,alimiter=limit=0.72:attack=2:release=45:latency=1:level=disabled,aresample=48000[aout]"
        )
        maps += ["-map", "[aout]"]
        audio_opts = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]

    cmd += [
        "-filter_complex", ";".join(fc),
        *maps,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        *audio_opts,
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    print(f"COMPILED: {out_mp4} ({out_mp4.stat().st_size / (1024 * 1024):.2f} MB, {total_dur:.2f}s)")


def main() -> None:
    ap = argparse.ArgumentParser(description="2.5D Cinema Oil-Painted Diorama Animator & Multi-Platform Packager")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_grid = sub.add_parser("grid", help="Overlay 50px/100px labeled pixel coordinates + run NOIR_AUDIT")
    p_grid.add_argument("--image", required=True, help="Input painting path")
    p_grid.add_argument("--step", type=int, default=50, help="Grid spacing in pixels (default: 50)")
    p_grid.add_argument("--crop", help="Optional zoomed crop box x1,y1,x2,y2")
    p_grid.add_argument("--out", required=True, help="Output JPEG path")
    p_grid.set_defaults(func=cmd_grid)

    p_anim = sub.add_parser("animate", help="Animate a 16:9 oil painting with clean plates, 2x2 cel sprites & cinema film finish")
    p_anim.add_argument("--image", required=True, help="Source 16:9 painting path")
    p_anim.add_argument("--config", help="Optional JSON FX config")
    p_anim.add_argument("--audio", help="Optional stereo ambience or score track")
    p_anim.add_argument("--duration", type=float, default=6.0, help="Clip duration in seconds (default: 6.0)")
    p_anim.add_argument("--fps", type=int, default=30, help="Output frame rate (default: 30)")
    p_anim.add_argument("--out", required=True, help="Output 1080p MP4 path")
    p_anim.set_defaults(func=cmd_animate)

    p_qa = sub.add_parser("qa", help="Extract start/mid/end visual QA contact strip + run NOIR_AUDIT")
    p_qa.add_argument("--input", required=True, help="Rendered MP4 path")
    p_qa.add_argument("--crop", help="Optional zoomed crop box x1,y1,x2,y2")
    p_qa.add_argument("--out", required=True, help="Output QA JPEG strip path")
    p_qa.set_defaults(func=cmd_qa)

    p_pack = sub.add_parser("pack", help="Export 3s Live MP4, true-color infinite-loop WebP, <=4.9MB GIF, and PNG")
    p_pack.add_argument("--input", required=True, help="Input MP4 file or directory of MP4s")
    p_pack.add_argument("--out-dir", required=True, help="Output directory")
    p_pack.add_argument("--max-webp-mb", type=float, default=5.8, help="Max WebP size in MB (default: 5.8)")
    p_pack.add_argument("--max-gif-mb", type=float, default=4.9, help="Max GIF size in MB (default: 4.9)")
    p_pack.set_defaults(func=cmd_pack)

    p_comp = sub.add_parser("compile", help="Stitch multiple 1080p clips with cross-dissolves + 48kHz audio")
    p_comp.add_argument("--inputs", nargs="+", required=True, help="Ordered list of 1080p MP4 clips")
    p_comp.add_argument("--audio", help="Optional 48kHz soundtrack/ambience file")
    p_comp.add_argument("--clip-duration", type=float, default=None, help="Optional max clip duration clamp (default: auto-probe)")
    p_comp.add_argument("--fade", type=float, default=0.55, help="Cross-dissolve duration in seconds")
    p_comp.add_argument("--out", required=True, help="Output compilation MP4 path")
    p_comp.set_defaults(func=cmd_compile)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
