import importlib.machinery
import importlib.util
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
MOD_PATH = os.path.join(ROOT, "bin", "warp-refine")
loader = importlib.machinery.SourceFileLoader("warp_refine", MOD_PATH)
spec = importlib.util.spec_from_loader("warp_refine", loader)
wr = importlib.util.module_from_spec(spec)
loader.exec_module(wr)


def _synth_syllables(duration_s, sr, warp_fn):
    """Synthesise a rich formant-modulated signal with frequent consonant notches."""
    t = np.arange(int(duration_s * sr)) / float(sr)
    tau = warp_fn(t)
    # Slowly varying vowel formants + 2.5 Hz syllable consonant-closure modulation
    f0 = 140.0 + 20.0 * np.sin(2 * np.pi * 0.3 * tau)
    f1 = 500.0 + 250.0 * np.sin(2 * np.pi * 1.1 * tau)
    f2 = 1600.0 + 700.0 * np.cos(2 * np.pi * 1.7 * tau)
    # Periodic nasal/bilabial high-band closure notches every 0.45 s
    gate_hf = 0.15 + 0.85 * (0.5 + 0.5 * np.tanh(8.0 * np.cos(2 * np.pi * tau / 0.45)))
    sig = (
        0.5 * np.sin(2 * np.pi * np.cumsum(f0) / sr)
        + 0.35 * gate_hf * np.sin(2 * np.pi * np.cumsum(f1) / sr)
        + 0.25 * gate_hf * np.sin(2 * np.pi * np.cumsum(f2) / sr)
    )
    return sig.astype(np.float32)


def test_formant_gesture_lock_recovers_nonlinear_warp():
    sr = 16000
    dur = 12.0

    # Planted smooth nonlinear timing drift (+-90 ms sinusoidal rubato!)
    def true_q(r):
        return r + 0.09 * np.sin(2 * np.pi * r / 8.0)

    # Reference uses identity time; query has events at q = true_q(r), so query(t) = ref(true_q^-1(t))
    t_grid = np.linspace(0, dur, 2000)
    q_grid = true_q(t_grid)

    def inv_q(t):
        return np.interp(t, q_grid, t_grid)

    x_ref = _synth_syllables(dur, sr, lambda t: t)
    x_qry = _synth_syllables(dur, sr, inv_q)

    f_ref = wr.logmel_bands(x_ref, sr=sr)
    f_qry = wr.logmel_bands(x_qry, sr=sr)

    # Coarse starting map is deliberately naive identity (off by up to 90 ms!)
    coarse_r = list(np.linspace(0, dur, 25))
    coarse_q = list(coarse_r)

    peaks = wr.gesture_peaks(f_ref, 1.0, dur - 1.0)
    assert len(peaks) >= 15

    anchors = wr.lock_gestures(f_ref, f_qry, coarse_r, coarse_q, peaks)
    anchors = wr.filter_outliers(anchors)
    assert len(anchors) >= 12

    out_grid, walked, knot_grid, q_knots, _ = wr.solve_smooth_curve(
        anchors, coarse_r, coarse_q, 1.0, dur - 1.0, lam=0.005
    )

    eval_r = np.arange(1.5, dur - 1.5, 0.1)
    est_q = np.interp(eval_r, out_grid, walked)
    err_ms = np.abs(est_q - true_q(eval_r)) * 1000.0
    assert np.median(err_ms) < 8.0, f"median error too high: {np.median(err_ms):.1f} ms"
    assert np.percentile(err_ms, 90) < 15.0, f"p90 error too high: {np.percentile(err_ms, 90):.1f} ms"

    spd = np.diff(q_knots) / np.diff(knot_grid)
    assert spd.min() >= 0.80 and spd.max() <= 1.25
