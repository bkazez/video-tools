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


    # 3) Planted 190 ms phrase-entry step jump across a rest (Huber linear tail must follow)
    shifts_wide = np.arange(-240, 241, 5, dtype=np.float64)
    true_step = np.where(t < 14.0, 90.0, -100.0)
    cost_step = np.full((M, len(shifts_wide)), 8.0)
    for m in range(M):
        if 48 <= m < 60:
            cost_step[m] = 7.95  # uninformative organ/breath interlude
        else:
            cost_step[m] = 8.0 - 2.2 * np.exp(-0.5 * ((shifts_wide - true_step[m]) / 45.0) ** 2)
    d_step, _ = av.viterbi_residual_path(cost_step, floors, shifts_wide)
    act_step = (t < 11.5) | (t > 16.0)
    assert np.mean(np.abs(d_step[act_step] - true_step[act_step])) < 10.0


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
    # Default clean_audio=True presets
    assert av.resolve_bias_ms() == 23.0
    assert av.resolve_bias_ms(camera_mic=True) == 47.0
    assert av.resolve_bias_ms(acoustic="dry") == 23.0
    assert av.resolve_bias_ms(acoustic="room") == 47.0
    assert av.resolve_bias_ms(acoustic="church") == 65.0
    # Raw (--no-clean-audio) presets
    assert av.resolve_bias_ms(clean_audio=False) == 18.0
    assert av.resolve_bias_ms(camera_mic=True, clean_audio=False) == 43.0
    assert av.resolve_bias_ms(acoustic="church", clean_audio=False) == 65.0
    # Explicit override always wins
    assert av.resolve_bias_ms(bias_ms=52.5, acoustic="church") == 52.5


def test_clean_audio_for_syncnet_suppresses_organ_drone_preserves_vocal_transients():
    sr = 16000
    t = np.arange(sr * 3, dtype=np.float64) / sr
    # Steady pipe organ drone (150 Hz pedal + 440 Hz chord) + intermittent 1600 Hz vocal bursts
    drone = 0.5 * np.sin(2.0 * np.pi * 150.0 * t) + 0.4 * np.sin(2.0 * np.pi * 440.0 * t)
    burst_env = ((t > 1.0) & (t < 1.25)) | ((t > 2.0) & (t < 2.25))
    voice = 0.35 * burst_env.astype(np.float64) * np.sin(2.0 * np.pi * 1600.0 * t)
    mix = (drone + voice).astype(np.float32)

    cleaned = av.clean_audio_for_syncnet(mix, sr=sr)
    assert len(cleaned) == len(mix)
    assert np.all(np.isfinite(cleaned))
    # Voice-to-drone power ratio must rise dramatically after cleanup
    raw_ratio = np.mean(mix[burst_env] ** 2) / (np.mean(mix[~burst_env] ** 2) + 1e-12)
    clean_ratio = np.mean(cleaned[burst_env] ** 2) / (np.mean(cleaned[~burst_env] ** 2) + 1e-12)
    assert clean_ratio > raw_ratio * 3.0, f"expected >3x burst-to-drone gain, got {clean_ratio/raw_ratio:.2f}x"


def test_build_syncnet_cost_does_not_create_fake_boundary_valleys():
    """Out-of-bounds video lookups near t=0 / t=end must not clamp to frame 0 and fire false conf."""
    rng = np.random.default_rng(7)
    vfps = 25.0
    im_np = rng.standard_normal((250, 32))  # 10 s video
    cc_np = rng.standard_normal((1000, 32))  # 10 s audio at 100 Hz
    t_grid = np.arange(0.0, 9.5, 0.25)
    shifts_ms = np.arange(-200, 201, 20, dtype=np.float64)

    # 1) Uncorrelated noise stays near-zero conf even at boundaries
    cost, floors = av._build_syncnet_cost(im_np, vfps, cc_np, t_grid, t_grid, shifts_ms, sigma_s=0.6, bias_ms=0.0)
    confs = floors - np.min(cost, axis=1)
    assert np.all(np.isfinite(cost)) and np.all(np.isfinite(floors))
    assert np.max(confs) < 0.8, f"uncorrelated boundary noise produced fake conf: {np.max(confs):.2f}"

    # 2) Extreme frame 0 / N-1 must not be repeatedly clamped into negative/positive floor shifts at t=0/end
    im_edge = im_np.copy()
    im_edge[0] = 50.0
    im_edge[-1] = -50.0
    cost_e, floors_e = av._build_syncnet_cost(im_edge, vfps, cc_np, t_grid, t_grid, shifts_ms, sigma_s=0.6, bias_ms=0.0)
    confs_e = floors_e - np.min(cost_e, axis=1)
    # Without masking, clamping frame 0 across negative floor shifts gives confs_e[0] > 100.
    assert confs_e[0] < 3.0 and confs_e[-1] < 3.0, f"edge clamping blew up boundary conf: {confs_e[0]:.1f}, {confs_e[-1]:.1f}"


def test_detect_local_sync_breaks_catches_missed_syllable_and_passes_clean():
    """Zero-lag 1.5s break check must pass on clean 0 ms synced embeddings and catch a 240 ms local miss."""
    rng = np.random.default_rng(11)
    # Build smoothly varying unit-scale embeddings at 100 Hz (12 s = 1200 frames)
    raw = rng.standard_normal((1200, 32))
    from scipy.ndimage import gaussian_filter1d
    base = gaussian_filter1d(raw, sigma=6.0, axis=0)
    base /= np.linalg.norm(base, axis=1, keepdims=True)
    base *= 6.0  # SyncNet-like norm (~6-8)

    # Clean 0 ms control: 25 fps video matches 100 Hz audio exactly
    im_clean = base[::4].copy()
    cc_clean = base.copy()
    breaks_clean = av.detect_local_sync_breaks(im_clean, 25.0, cc_clean, bias_ms=0.0)
    assert breaks_clean == [], f"false alarm on clean 0 ms control: {breaks_clean}"

    # Plant a 2.0 s local sync break at t=5.0..7.0s (video shifted by 240 ms = 6 frames)
    im_broken = im_clean.copy()
    im_broken[125:175] = im_clean[131:181]
    breaks = av.detect_local_sync_breaks(im_broken, 25.0, cc_clean, bias_ms=0.0, start_offset_s=10.0)
    assert len(breaks) >= 1, "failed to detect planted 240 ms local break"
    assert any(14.5 <= b["video_start_s"] <= 16.5 for b in breaks), f"wrong timestamp: {breaks}"
