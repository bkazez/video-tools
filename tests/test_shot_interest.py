import importlib.machinery
import importlib.util
from pathlib import Path
import numpy as np

BIN = Path(__file__).resolve().parents[1] / "bin" / "shot-interest"
loader = importlib.machinery.SourceFileLoader("shot_interest", str(BIN))
spec = importlib.util.spec_from_loader("shot_interest", loader)
si = importlib.util.module_from_spec(spec)
loader.exec_module(si)


def test_static_grainy_scene_scores_static():
    rng = np.random.default_rng(0)
    base = np.full((15, 27, 48), 40.0, dtype=np.float32)
    base[:, 8:20, 16:32] = 120.0
    noisy = np.clip(base + rng.normal(0, 1.5, base.shape).astype(np.float32), 0, 255)
    res = si.score_frames(noisy, sample_fps=5.0)
    assert res["verdict"] == "STATIC", res
    assert res["interest"] < 0.8, res


def test_macro_sweep_beats_static_and_small_jitter():
    # Small high-contrast jitter (1 block oscillation)
    jitter = np.full((15, 27, 48), 20.0, dtype=np.float32)
    for t in range(15):
        x = 20 + (t % 2)
        jitter[t, 6:22, x : x + 6] = 180.0
    res_jitter = si.score_frames(jitter, sample_fps=5.0)

    # Large smooth macro sweep across 12 blocks (like a head kick or manual shift)
    sweep = np.full((15, 27, 48), 20.0, dtype=np.float32)
    for t in range(15):
        x = int(8 + t * 1.6)
        sweep[t, 6:22, x : x + 10] = 180.0
    res_sweep = si.score_frames(sweep, sample_fps=5.0)

    assert res_sweep["verdict"] == "ACTIVE", res_sweep
    assert res_sweep["net_peak"] > res_jitter["net_peak"] * 2.0, (res_sweep, res_jitter)
    assert res_sweep["interest"] > res_jitter["interest"], (res_sweep, res_jitter)


def test_scan_finds_planted_active_window():
    frames = np.full((50, 27, 48), 30.0, dtype=np.float32)
    # Plant a strong sweep only in frames 25..38 (5.0s .. 7.6s at 5 fps)
    for t in range(50):
        x = 12 if t < 25 else (12 + (t - 25) * 2 if t < 38 else 38)
        frames[t, 6:20, x : min(48, x + 8)] = 190.0
    wins = si.scan_frames(frames, sample_fps=5.0, window_s=2.4, step_s=0.4, top=3)
    assert wins, "expected scan results"
    best = wins[0]
    assert 4.4 <= best["start_s"] <= 6.0, best
    assert best["verdict"] == "ACTIVE", best
