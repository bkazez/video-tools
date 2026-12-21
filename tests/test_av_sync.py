import importlib.machinery
import importlib.util
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
MOD_PATH = os.path.join(ROOT, "bin", "av-sync")
loader = importlib.machinery.SourceFileLoader("av_sync", MOD_PATH)
spec = importlib.util.spec_from_loader("av_sync", loader)
av = importlib.util.module_from_spec(spec)
loader.exec_module(av)


def test_parabolic_refine_subframe_accuracy():
    xs = np.arange(11, dtype=np.float64)
    true_min = 5.32
    vals = (xs - true_min) ** 2 + 1.0
    sub = av.parabolic_refine(vals, 5)
    assert abs((5 + sub) - true_min) < 1e-6
    assert av.parabolic_refine(vals, 0) == 0.0
    assert av.parabolic_refine(vals, 10) == 0.0


def test_score_distance_curve_recovers_planted_shifts_and_rejects_flat():
    shifts = np.arange(-1000, 1001, 20, dtype=np.float64)
    # Planted +120 ms audio-late shift + 18 ms calibrated bias -> minimum at +138 ms
    raw_true = 120.0 + av.DRY_MIC_BIAS_MS
    dists = 8.0 - 2.5 * np.exp(-0.5 * ((shifts - raw_true) / 60.0) ** 2)
    res = av.score_distance_curve(dists, shifts, bias_ms=av.DRY_MIC_BIAS_MS)
    assert abs(res["error_ms"] - 120.0) < 1.5
    assert res["conf"] > 2.0
    assert not res["at_edge"]

    # Negative shift (-80 ms)
    raw_neg = -80.0 + av.DRY_MIC_BIAS_MS
    dists_neg = 8.0 - 2.0 * np.exp(-0.5 * ((shifts - raw_neg) / 60.0) ** 2)
    res_neg = av.score_distance_curve(dists_neg, shifts, bias_ms=av.DRY_MIC_BIAS_MS)
    assert abs(res_neg["error_ms"] - (-80.0)) < 1.5

    # Wrong-take / flat curve has near-zero confidence
    flat = np.full_like(shifts, 8.0)
    res_flat = av.score_distance_curve(flat, shifts)
    assert res_flat["conf"] < 0.01


def test_compute_file_seek_handles_sq_slow_motion():
    ss, dur, ratio = av.compute_file_seek(230.68, 76.0, container_fps=25.0, capture_fps=50.0)
    assert abs(ratio - 2.0) < 1e-9
    assert abs(ss - 461.36) < 1e-6
    assert abs(dur - 152.0) < 1e-6

    ss2, dur2, ratio2 = av.compute_file_seek(10.0, 30.0, container_fps=25.0, capture_fps=None)
    assert ratio2 == 1.0 and ss2 == 10.0 and dur2 == 30.0


def test_viterbi_residual_path_clean_control_and_planted_drift():
    shifts = np.arange(-140, 141, 5, dtype=np.float64)
    M = 120
    t = np.arange(M) * 0.25

    # 1) Clean 0 ms control: must stay tightly near 0 even with a noisy silent stretch
    cost_clean = np.full((M, len(shifts)), 8.0)
    floors = np.full(M, 8.0)
    for m in range(M):
        if 40 <= m < 55:
            # Low-confidence noisy pause with edge fake minimum
            cost_clean[m] = 7.9 - 0.3 * (shifts == -140)
        else:
            cost_clean[m] = 8.0 - 2.0 * np.exp(-0.5 * (shifts / 45.0) ** 2)
    d_clean, conf_clean = av.viterbi_residual_path(cost_clean, floors, shifts)
    assert np.max(np.abs(d_clean)) < 2.0
    assert np.all(conf_clean[40:55] < 0.90)

    # 2) Planted smooth drift (+25 + 50 sin) with a silent bridge in the middle
    true_err = 25.0 + 50.0 * np.sin(2.0 * np.pi * t / 15.0)
    cost_drift = np.full((M, len(shifts)), 8.0)
    for m in range(M):
        if 48 <= m < 56:
            cost_drift[m] = 7.95  # uninformative pause
        else:
            cost_drift[m] = 8.0 - 2.2 * np.exp(-0.5 * ((shifts - true_err[m]) / 45.0) ** 2)
    d_rec, _ = av.viterbi_residual_path(cost_drift, floors, shifts)
    active = np.ones(M, dtype=bool)
    active[48:56] = False
    assert np.mean(np.abs(d_rec[active] - true_err[active])) < 6.0


def test_apply_residual_to_warp_preserves_monotonicity_and_bounds():
    ref = np.linspace(0.0, 40.0, 401)
    qry = ref * 1.0
    model = {"map": [qry.tolist(), ref.tolist()], "cost": 0.02}
    t_grid = np.arange(10.0, 30.01, 0.25)
    # Apply a steep negative step that would violate monotonicity if unguarded
    delta_ms = np.where(t_grid < 20.0, 80.0, -80.0)
    out = av.apply_residual_to_warp(model, t_grid, delta_ms, min_speed=0.5)
    q_out = np.asarray(out["map"][0])
    r_out = np.asarray(out["map"][1])
    assert np.all(np.diff(q_out) >= 0.0)
    # Outside refined span stays untouched
    assert abs(q_out[0] - 0.0) < 1e-9
    assert abs(q_out[-1] - 40.0) < 1e-9
    assert out["cost"] == 0.02
    assert len(q_out) == len(r_out) == 401


def test_resolve_bias_ms_presets_and_overrides():
    assert av.resolve_bias_ms() == av.DRY_MIC_BIAS_MS
    assert av.resolve_bias_ms(camera_mic=True) == av.CAMERA_MIC_BIAS_MS
    assert av.resolve_bias_ms(acoustic="dry") == 18.0
    assert av.resolve_bias_ms(acoustic="room") == 43.0
    assert av.resolve_bias_ms(acoustic="church") == 65.0
    assert av.resolve_bias_ms(bias_ms=52.5, acoustic="church") == 52.5
