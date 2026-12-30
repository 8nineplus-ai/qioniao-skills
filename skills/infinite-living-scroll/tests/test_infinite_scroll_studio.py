#!/usr/bin/env python3
"""End-to-end synthetic regression test for infinite_scroll_studio.py (all 6 subcommands)."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import cv2
import numpy as np

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "infinite_scroll_studio.py"
sys.path.insert(0, str(SCRIPT.parent))
import infinite_scroll_studio as studio


def _write_sine_wav(path: Path, freq: float, dur: float = 2.5, sr: int = 48000, amp: float = 0.25) -> None:
    n = int(round(dur * sr))
    t = np.arange(n, dtype=np.float32) / sr
    sig = (np.sin(2.0 * math.pi * freq * t) * amp * 32767.0).astype(np.int16)
    stereo = np.stack([sig, sig], axis=1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())


class TestInfiniteScrollStudio(unittest.TestCase):
    def test_edge_guards_and_mist_finite(self) -> None:
        # Verify periodic mist has ZERO NaN on all rows including 1px..80px heights
        for h in (1, 2, 3, 80):
            m = studio._build_periodic_mist(960, h)
            self.assertEqual(m.shape, (h, 960))
            self.assertTrue(np.isfinite(m).all())
        # Solid-black phaseCorrelate must return zero shift
        black = np.zeros((64, 64, 3), dtype=np.uint8)
        self.assertEqual(studio._phase_align(black, black), (0.0, 0.0, 0.0))
        # Empty audio guard & huge xfade clamp guard
        with self.assertRaises(ValueError):
            studio._make_circular_bed(np.zeros((0, 2), dtype=np.float32), 1000, 100)
        tiny = np.ones((200, 2), dtype=np.float32) * 0.1
        out = studio._make_circular_bed(tiny, 1000, 99999)
        self.assertEqual(out.shape, (1000, 2))
        self.assertTrue(np.isfinite(out).all())

    def test_full_six_step_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "spans").mkdir()
            (root / "rooms").mkdir()
            (root / "sprites").mkdir()
            (root / "audio").mkdir()

            # Build a smooth horizontally periodic synthetic ground-truth panorama (W=960, H=320)
            W_GT, H = 960, 320
            xs = np.linspace(0, 2 * math.pi, W_GT, endpoint=False)
            ys = np.linspace(0, 1, H)[:, None]
            gt = np.zeros((H, W_GT, 3), dtype=np.uint8)
            gt[:, :, 0] = np.clip(60 + 50 * np.sin(xs * 2)[None, :] + 80 * ys, 0, 255)
            gt[:, :, 1] = np.clip(80 + 40 * np.cos(xs * 3)[None, :] + 60 * (1 - ys), 0, 255)
            gt[:, :, 2] = np.clip(100 + 60 * np.sin(xs * 4 + 0.5)[None, :] * ys, 0, 255)
            # Draw horizontal band anchors so phaseCorrelate has crisp structure
            cv2.line(gt, (0, 160), (W_GT - 1, 160), (220, 190, 120), 3)
            cv2.line(gt, (0, 240), (W_GT - 1, 240), (140, 200, 240), 3)
            for x in range(40, W_GT, 80):
                cv2.rectangle(gt, (x, 120), (x + 28, 220), (180, 140, 90), 2)

            # Slice into 3 overlapping spans + 1 closing seam
            cv2.imwrite(str(root / "spans" / "s1.png"), gt[:, 0:360])
            cv2.imwrite(str(root / "spans" / "s2.png"), gt[:, 270:630])
            cv2.imwrite(str(root / "spans" / "s3.png"), gt[:, 540:900])
            # Closing seam bridges [820..960] -> [0..60] (width 200, ov_l=80, ov_r=60 -> net 60 -> total 960!)
            seam = np.hstack([gt[:, 820:960], gt[:, 0:60]])
            cv2.imwrite(str(root / "spans" / "seam.png"), seam)

            # 2x2 micro-stage room sheet
            roi = gt[120:200, 100:220]
            q_frames = []
            for k in range(4):
                fr = roi.copy()
                cv2.circle(fr, (40 + k * 8, 40), 8, (40, 180, 255), -1)
                q_frames.append(fr)
            sheet_room = np.vstack([np.hstack([q_frames[0], q_frames[1]]), np.hstack([q_frames[2], q_frames[3]])])
            cv2.imwrite(str(root / "rooms" / "room_2x2.png"), sheet_room)

            # 2x2 green-screen hero sprite sheet
            sp_q = []
            for k in range(4):
                q = np.full((80, 80, 3), (0, 255, 0), dtype=np.uint8)
                cv2.circle(q, (40, 42 - (k % 2) * 3), 18, (30, 80, 230), -1)
                sp_q.append(q)
            sheet_sp = np.vstack([np.hstack([sp_q[0], sp_q[1]]), np.hstack([sp_q[2], sp_q[3]])])
            cv2.imwrite(str(root / "sprites" / "boat_2x2.png"), sheet_sp)

            # Audio beds & spatial foley
            _write_sine_wav(root / "audio" / "music.wav", 220.0, dur=2.2)
            _write_sine_wav(root / "audio" / "foley.wav", 660.0, dur=1.8)

            cfg = {
                "canvas_height": H,
                "bands": [0, 160, 240, H],
                "stitch": {
                    "spans": [
                        {"path": "spans/s1.png", "width": 360, "overlap_left": 0},
                        {"path": "spans/s2.png", "width": 360, "overlap_left": 90},
                        {"path": "spans/s3.png", "width": 360, "overlap_left": 90},
                    ],
                    "closing_seam": {
                        "path": "spans/seam.png",
                        "width": 200,
                        "overlap_left": 80,
                        "overlap_right": 60,
                    },
                    "lab_strength": 0.6,
                    "crispness": 0.0,
                },
                "render": {
                    "panorama": "master.png",
                    "fps": 12,
                    "duration_sec": 3.0,
                    "viewport_width": 240,
                    "output_width": 240,
                    "output_height": 320,
                    "crf": 20,
                    "micro_stages": [
                        {"name": "r1", "sheet": "rooms/room_2x2.png", "box": [100, 120, 220, 200], "cycles_per_loop": 2, "feather_px": 8}
                    ],
                    "sprites": [
                        {
                            "name": "boat",
                            "sheet": "sprites/boat_2x2.png",
                            "target_height": 44,
                            "anchor_mode": "union_bottom",
                            "cycles_per_loop": 3,
                            "motion": "antipode_travel",
                            "t_center_sec": 1.5,
                            "t_span_sec": 1.8,
                            "x_start": 300,
                            "x_end": 620,
                            "y_base": 280,
                            "shadow_rx": 14,
                            "shadow_ry": 4,
                            "shadow_alpha": 0.25,
                        }
                    ],
                    "lanterns": [{"x": 200, "y": 170, "radius": 14, "sway_amp_px": 2.0, "cycles": 2}],
                    "mist_band": {"enabled": True, "y_top": 10, "y_bottom": 90, "opacity": 0.14, "drift_cycles": 1},
                },
                "audio": {
                    "sample_rate": 48000,
                    "duration_sec": 3.0,
                    "circular_pad_sec": 0.5,
                    "true_peak_limit": 0.724436,
                    "beds": [{"name": "music", "path": "audio/music.wav", "gain_db": -8.0, "xfade_sec": 0.4}],
                    "spatial_sources": [
                        {"name": "bell", "path": "audio/foley.wav", "x_world": 480.0, "gain_db": -6.0, "falloff_px": 220.0, "pan_strength": 0.85}
                    ],
                },
            }
            cfg_path = root / "config.json"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

            def run_cli(*args: str) -> dict:
                res = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=True, timeout=120)
                return json.loads(res.stdout)

            # 1. stitch
            st = run_cli("stitch", "--config", str(cfg_path), "--out", str(root / "master.png"))
            self.assertEqual(st["shape"], [960, 320])
            self.assertLess(st["wrap_edge_mae"], 12.0)

            # 2. grid
            gr = run_cli("grid", "--image", str(root / "master.png"), "--step", "100", "--out", str(root / "grid.jpg"))
            self.assertTrue((root / "grid.jpg").exists())
            self.assertEqual(gr["size"], [960, 320])

            # 3. render
            rn = run_cli("render", "--config", str(cfg_path), "--out", str(root / "silent.mp4"))
            self.assertEqual(rn["frames"], 36)
            self.assertTrue((root / "silent.mp4").exists())

            # 4. qa
            qa = run_cli("qa", "--video", str(root / "silent.mp4"), "--panorama", str(root / "master.png"), "--out", str(root / "qa.jpg"))
            self.assertTrue((root / "qa.jpg").exists())
            self.assertIsNotNone(qa["wrap_seam_mae"])

            # 5. audio (also verify antipode spatial continuity — zero stereo click!)
            wav_out = root / "master_check.wav"
            au = run_cli("audio", "--config", str(cfg_path), "--video", str(root / "silent.mp4"), "--wav-out", str(wav_out), "--out", str(root / "sound.mp4"))
            self.assertTrue((root / "sound.mp4").exists())
            self.assertLess(au["peak_dbfs"], -2.0)
            self.assertLess(au["loop_seam_delta"], 0.15)
            # Check max single-sample delta across the entire spatial WAV (catches antipode clicks)
            pcm = studio._read_f32_stereo(wav_out, 48000)
            max_step = float(np.max(np.abs(np.diff(pcm, axis=0))))
            self.assertLess(max_step, 0.06, f"Detected stereo click / antipode jump: {max_step}")
            # Guard against clobbering bed input
            clobber = subprocess.run(
                [sys.executable, str(SCRIPT), "audio", "--config", str(cfg_path), "--out", str(root / "audio" / "music.wav")],
                capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(clobber.returncode, 0)

            # 6. pack
            pk = run_cli("pack", "--input", str(root / "sound.mp4"), "--out-dir", str(root / "kit"), "--loops", "2", "--gif-seconds", "2.0")
            self.assertTrue(pk["files"]["gif_wechat"]["under_5mb"])
            self.assertTrue(Path(pk["files"]["mp4_3x4"]["path"]).exists())
            self.assertTrue(Path(pk["files"]["mp4_9x16"]["path"]).exists())
            self.assertTrue(Path(pk["files"]["hero_png"]["path"]).exists())


if __name__ == "__main__":
    unittest.main()
