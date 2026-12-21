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
    """Synthesise a formant-modulated signal with frequent consonant notches."""
    t = np.arange(int(duration_s * sr)) / float(sr)
    tau = warp_fn(t)
    f0 = 140.0 + 20.0 * np.sin(2 * np.pi * 0.3 * tau)
    f1 = 500.0 + 250.0 * np.sin(2 * np.pi * 1.1 * tau)
    f2 = 1600.0 + 700.0 * np.cos(2 * np.pi * 1.7 * tau)
    gate_hf = 0.15 + 0.85 * (0.5 + 0.5 * np.tanh(8.0 * np.cos(2 * np.pi * tau / 0.45)))
    sig = (
        0.5 * np.sin(2 * np.pi * np.cumsum(f0) / sr)
        + 0.35 * gate_hf * np.sin(2 * np.pi * np.cumsum(f1) / sr)
        + 0.25 * gate_hf * np.sin(2 * np.pi * np.cumsum(f2) / sr)
    )
    return sig.astype(np.float32)


def test_viterbi_recovers_nonlinear_rubato_and_phrase_step():
    sr = 16000
    dur = 14.0

    # Planted smooth +-80 ms rubato PLUS a sharp +110 ms phrase-entry shift around t=7s!
    def true_q(r):
        return r + 0.08 * np.sin(2 * np.pi * r / 9.0) + 0.11 / (1.0 + np.exp(-3.0 * (r - 7.0)))

    t_grid = np.linspace(0, dur, 3000)
    q_grid = true_q(t_grid)

    def inv_q(t):
        return np.interp(t, q_grid, t_grid)

    x_ref = _synth_syllables(dur, sr, lambda t: t)
    x_qry = _synth_syllables(dur, sr, inv_q)

    f_ref = wr.logmel_bands(x_ref, sr=sr)
    f_qry = wr.logmel_bands(x_qry, sr=sr)

    # Coarse naive linear starting map (misses both the rubato and the 110 ms step!)
    coarse_r = list(np.linspace(0, dur, 29))
    coarse_q = list(coarse_r)

    out_grid, walked, ts, q_sm, _ = wr.solve_viterbi(
        f_ref, f_qry, coarse_r, coarse_q, 1.0, dur - 1.0,
        step_s=0.15, max_shift=0.30, alpha=1.2,
    )

    eval_r = np.arange(1.5, dur - 1.5, 0.1)
    est_q = np.interp(eval_r, out_grid, walked)
    err_ms = np.abs(est_q - true_q(eval_r)) * 1000.0
    assert np.median(err_ms) < 8.0, f"median error too high: {np.median(err_ms):.1f} ms"
    assert np.percentile(err_ms, 90) < 15.0, f"p90 error too high: {np.percentile(err_ms, 90):.1f} ms"

    # Closed-loop warped-audio residual check
    x_wrp = wr.warp_audio_by_map(x_qry, sr, out_grid, walked, 1.0, dur - 1.0)
    x_ref_seg = x_ref[int(1.0 * sr):int((dur - 1.0) * sr)]
    errs = wr.measure_residual(x_ref_seg, x_wrp, sr=sr)
    assert len(errs) >= 5
    ea = np.abs([e[1] for e in errs])
    assert np.median(ea) <= 10.0, f"audio residual median too high: {np.median(ea):.1f} ms"
