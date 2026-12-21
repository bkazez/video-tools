#!/usr/bin/env python3
"""Real-video retime-corruption torture benchmark for `bin/av-sync`.

Takes hardware-synced singing footage (Sony ZV-E10M2 + 48 kHz GCC-PHAT-locked
studio vocal stems), constructs BOTH a dry studio condition and an adversarial
sustained-organ + 3.2 s church-reverb torture condition, physically resamples
the video frames along known timing corruption curves (global shift, rubato,
phrase-entry jump, fast legato wobble, plus clean 0 ms and wrong-take controls),
and scores `bin/av-sync` black-box recovery against the exact ground-truth curve.

Usage:
    benchmarks/av_sync_torture.py --work-dir /tmp/avsync_torture \
        --video-1 /path/to/gt_front_1.mp4 --voc-1 /path/to/01-Voc.wav --voc-1-start 2699.8435 \
        --video-2 /path/to/gt_front_2.mp4 \
        --organ /path/to/organ_interlude.wav --organ-start 80.0
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
AV_SYNC_BIN = os.path.join(REPO_ROOT, "bin", "av-sync")


def load_pcm_f32(path, sr=16000, ss=0.0, dur=None):
    cmd = ["ffmpeg", "-v", "error"]
    if ss > 0:
        cmd += ["-ss", f"{ss:.6f}"]
    cmd += ["-i", path]
    if dur is not None:
        cmd += ["-t", f"{dur:.6f}"]
    cmd += ["-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav_s24(path, x, sr=16000):
    x_clip = np.clip(x, -0.98, 0.98).astype(np.float32)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1",
         "-i", "-", "-c:a", "pcm_s24le", path],
        input=x_clip.tobytes(), check=True,
    )


def synth_church_reverb_and_organ(voc, organ, sr=16000, rt60=3.2, wet=0.55, organ_rel_db=0.0, seed=42):
    """Add realistic 3.2 s church cathedral tail + real sustained pipe organ bed.

    Preserves exact 0.00 ms direct-sound arrival (impulse peak at sample 0) while
    smearing vowel decays and adding loud sustained organ chords across every rest.
    """
    from scipy.signal import fftconvolve, butter, filtfilt

    rng = np.random.default_rng(seed)
    n_ir = int(round(rt60 * sr))
    t = np.arange(n_ir, dtype=np.float64) / sr
    # Realistic church IR: direct impulse at sample 0 + dense exponentially decaying diffuse tail
    # with low-pass air absorption (bright early reflections, darker long tail).
    decay = np.exp(-6.9078 * t / rt60)
    noise = rng.standard_normal(n_ir) * decay
    b_lp, a_lp = butter(2, 2400.0 / (sr / 2.0), btype="low")
    tail = filtfilt(b_lp, a_lp, noise)
    # Zero out first 18 ms pre-delay so direct sound stays causal at t=0.
    pre = int(0.018 * sr)
    tail[:pre] = 0.0
    tail = tail / (np.sqrt(np.sum(tail ** 2)) + 1e-12) * wet
    ir = tail.astype(np.float32)
    ir[0] = 1.0

    verbed = fftconvolve(voc, ir, mode="full")[:len(voc)].astype(np.float32)

    # Loop/trim organ bed to match voc length and match RMS at organ_rel_db relative to voice.
    if len(organ) < len(voc):
        reps = int(np.ceil(len(voc) / max(1, len(organ))))
        organ = np.tile(organ, reps)
    org = organ[:len(voc)].astype(np.float32)

    v_rms = float(np.sqrt(np.mean(voc ** 2)) + 1e-9)
    o_rms = float(np.sqrt(np.mean(org ** 2)) + 1e-9)
    org_gain = (v_rms / o_rms) * (10.0 ** (organ_rel_db / 20.0))

    mix = verbed + org * org_gain
    peak = float(np.max(np.abs(mix)) + 1e-9)
    if peak > 0.92:
        mix = mix * (0.92 / peak)
    return mix.astype(np.float32)


def make_corrupted_video(src_video, out_video, tau_fn, fps=25.0, dur_s=26.0):
    """Physically resample real video frames so output frame k shows source time tau_fn(k/fps).

    tau_fn(t) returns source video seconds. Adding +0.12 s means source time is
    ahead of output time by +120 ms (picture is 120 ms EARLY relative to audio).
    """
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0", src_video,
    ]).decode().strip().split(",")
    W0, H0 = int(probe[0]), int(probe[1])
    W, H = 960, 540
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", src_video,
        "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-",
    ])
    frame_bytes = W * H * 3 // 2
    n_src = len(raw) // frame_bytes

    n_out = int(round(dur_s * fps))
    proc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p",
        "-s", f"{W}x{H}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-an", out_video,
    ], stdin=subprocess.PIPE)
    for k in range(n_out):
        t_out = k / fps
        src_t = float(tau_fn(t_out))
        si = max(0, min(n_src - 1, int(round(src_t * fps))))
        proc.stdin.write(raw[si * frame_bytes:(si + 1) * frame_bytes])
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed writing {out_video}")


def compute_vocal_activity_mask(voc_dry, t_grid, sr=16000):
    """Identify active singing timestamps from the clean dry studio vocal stem."""
    from scipy.signal import butter, filtfilt

    b, a = butter(4, [300.0 / (sr / 2.0), 3500.0 / (sr / 2.0)], btype="band")
    vf = filtfilt(b, a, voc_dry)
    rms = np.array([
        np.sqrt(np.mean(vf[max(0, int((t - 0.15) * sr)):min(len(vf), int((t + 0.15) * sr))] ** 2) + 1e-12)
        for t in t_grid
    ])
    db = 20.0 * np.log10(rms + 1e-12)
    thresh = float(np.percentile(db, 30)) + 4.0
    return db >= thresh


# Torture regimes: tau_corrupt(t) = source time shown at output time t.
# T_PAD = 1.6 s (= exactly 40 frames at 25 fps, avoiding half-frame Banker's rounding)
# so negative shifts never clip against frame 0 and clean_0ms stays exact 25 fps.
T_PAD = 1.6


def regimes():
    return {
        "clean_0ms": lambda t: T_PAD + t,
        "global_120_rubato": lambda t: T_PAD + t + 0.120 + 0.070 * np.sin(2.0 * np.pi * t / 12.0),
        "phrase_entry_jump": lambda t: T_PAD + t + 0.140 - 0.190 / (1.0 + np.exp(-2.5 * (t - 13.0))),
        "fast_legato_wobble": lambda t: T_PAD + t + 0.065 * np.sin(2.0 * np.pi * t / 6.0),
    }


def run_av_sync_recovery(corrupted_mp4, target_wav, dur_s, extra_offset_args, extra_refine_args, work_dir, tag):
    """Black-box recovery using ONLY bin/av-sync offset + bin/av-sync refine (no ground truth!)."""
    # Step 1: Measure constant global offset of the corrupted video (nominal guess = 0.0 s).
    off_cmd = [
        AV_SYNC_BIN, "offset", corrupted_mp4, target_wav,
        "--at", "0.0", "--audio-start", "1.0", "--duration", f"{dur_s - 2.0:.1f}",
        "--window", "0.6", "--min-conf", "0.5", "--json", *extra_offset_args,
    ]
    p_off = subprocess.run(off_cmd, capture_output=True, text=True)
    if p_off.returncode != 0:
        return {"ok": False, "stage": "offset", "stderr": p_off.stderr.strip(), "stdout": p_off.stdout.strip()}
    off_res = json.loads(p_off.stdout)
    est_offset = float(off_res["measured_offset_s"])

    # Step 2: Refine from naive identity warp q(t) = t using est_offset!
    warp_in = os.path.join(work_dir, f"id_warp_{tag}.json")
    warp_out = os.path.join(work_dir, f"rec_warp_{tag}.json")
    grid = np.linspace(0.0, dur_s + 2.0, int((dur_s + 2.0) * 50) + 1)
    json.dump({"map": [grid.tolist(), grid.tolist()]}, open(warp_in, "w"))

    ref_cmd = [
        AV_SYNC_BIN, "refine",
        "--warp", warp_in, "--clip", corrupted_mp4,
        "--offset", f"{est_offset:.4f}",
        "--audio", target_wav,
        "--from", "0.0", "--to", f"{dur_s:.2f}",
        "--out", warp_out,
        *extra_refine_args,
    ]
    p_ref = subprocess.run(ref_cmd, capture_output=True, text=True)
    if p_ref.returncode != 0:
        return {"ok": False, "stage": "refine", "stderr": p_ref.stderr.strip(), "stdout": p_ref.stdout.strip()}
    rec = json.load(open(warp_out))
    return {
        "ok": True,
        "est_offset_s": est_offset,
        "offset_conf": off_res["conf"],
        "q": np.asarray(rec["map"][0], dtype=np.float64),
        "r": np.asarray(rec["map"][1], dtype=np.float64),
    }


def score_recovery(rec, tau_fn, t_eval, active_mask):
    """Compare recovered source-frame lookup against true identity (T_PAD + t).

    In corrupted_mp4, frame at time u shows original source time tau_fn(u).
    The recovery curve tells Fusion to read corrupted_mp4 at time:
        u_hat(t) = q(t) + est_offset
    So after fixing, output time t displays original source time:
        tau_fixed(t) = tau_fn(u_hat(t))
    Perfect recovery means tau_fixed(t) == T_PAD + t, i.e. residual == 0 ms!
    """
    err_before_ms = np.array([(tau_fn(t) - (T_PAD + t)) * 1000.0 for t in t_eval])
    u_hat = np.interp(t_eval, rec["r"], rec["q"]) + rec["est_offset_s"]
    tau_fixed = np.array([tau_fn(u) for u in u_hat])
    err_after_ms = (tau_fixed - (T_PAD + t_eval)) * 1000.0

    eb = np.abs(err_before_ms[active_mask])
    ea = np.abs(err_after_ms[active_mask])
    # First 3 s of active singing (the "Libera me" head-entry metric!)
    act_idx = np.where(active_mask)[0]
    head_t0 = t_eval[act_idx[0]]
    head_mask = active_mask & (t_eval <= head_t0 + 3.0)
    eh = np.abs(err_after_ms[head_mask])
    return {
        "before_mae_ms": round(float(np.mean(eb)), 1),
        "before_max_ms": round(float(np.max(eb)), 1),
        "after_mae_ms": round(float(np.mean(ea)), 1),
        "after_p90_ms": round(float(np.percentile(ea, 90)), 1),
        "after_max_ms": round(float(np.max(ea)), 1),
        "after_bias_ms": round(float(np.mean(err_after_ms[active_mask])), 1),
        "head3s_mae_ms": round(float(np.mean(eh)), 1),
        "offset_conf": rec["offset_conf"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--video-1", required=True, help="Hardware-synced singing video (e.g. gt_front_1.mp4)")
    ap.add_argument("--voc-1", required=True, help="GCC-PHAT-locked dry studio vocal WAV for video-1")
    ap.add_argument("--voc-1-start", type=float, required=True, help="Start sec in voc-1 matching video-1 t=0")
    ap.add_argument("--video-2", required=True, help="Different take video for wrong-take control")
    ap.add_argument("--organ", required=True, help="Pure sustained organ audio (no voice)")
    ap.add_argument("--organ-start", type=float, default=80.0)
    ap.add_argument("--dur", type=float, default=26.0)
    ap.add_argument("--organ-rel-db", type=float, default=0.0, help="Organ RMS relative to voice (0 dB = equal loud)")
    ap.add_argument("--rt60", type=float, default=3.2, help="Church reverb RT60 in seconds")
    ap.add_argument("--extra-args", default="", help="Extra flags passed to both offset and refine")
    ap.add_argument("--score-from", type=float, default=0.5, help="Start scoring active singing at this sec (skips pure instrumental intros)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    work = args.work_dir or tempfile.mkdtemp(prefix="avsync_torture_")
    os.makedirs(work, exist_ok=True)
    extra = args.extra_args.split() if args.extra_args.strip() else []

    # Prepare ground-truth audio tracks aligned to output t=0 (= source T_PAD):
    # Note: 01-Voc was GCC-PHAT locked to camera mic (which is ~9 ms later than close mic);
    # both dry and church_organ start at exact same sample (voc_1_start + T_PAD).
    sr = 16000
    voc_dry = load_pcm_f32(args.voc_1, sr=sr, ss=args.voc_1_start + T_PAD, dur=args.dur + 2.0)
    organ = load_pcm_f32(args.organ, sr=sr, ss=args.organ_start, dur=args.dur + 4.0)
    voc_church_org = synth_church_reverb_and_organ(voc_dry, organ, sr=sr, rt60=args.rt60, wet=0.55, organ_rel_db=args.organ_rel_db)

    dry_wav = os.path.join(work, "target_dry.wav")
    church_wav = os.path.join(work, "target_church_organ.wav")
    write_wav_s24(dry_wav, voc_dry, sr=sr)
    write_wav_s24(church_wav, voc_church_org, sr=sr)

    t_eval = np.arange(0.5, args.dur - 0.5, 0.1)
    active = compute_vocal_activity_mask(voc_dry, t_eval, sr=sr) & (t_eval >= args.score_from)

    # Render each physically corrupted video ONCE (keyed by T_PAD so edits rebuild cleanly)
    vids = {}
    for name, fn in regimes().items():
        vp = os.path.join(work, f"corrupt_{name}_p{int(round(T_PAD * 100))}.mp4")
        if not os.path.exists(vp):
            make_corrupted_video(args.video_1, vp, fn, fps=25.0, dur_s=args.dur)
        vids[name] = vp

    results = {"conditions": {}, "wrong_take_refused": None}
    conditions = [
        ("dry_studio", dry_wav, extra),
        ("organ_church_3.2s", church_wav, extra),
    ]
    t_start = time.time()
    for cond_name, wav_path, c_extra in conditions:
        results["conditions"][cond_name] = {}
        print(f"\n==================== CONDITION: {cond_name} (extra={c_extra}) ====================")
        print(f"{'Regime':20s} | {'Before MAE/Max':14s} | {'After MAE':9s} {'p90':6s} {'Max':6s} {'Bias':7s} {'Head3s':7s} | {'Conf':5s}")
        for r_name, fn in regimes().items():
            rec = run_av_sync_recovery(vids[r_name], wav_path, args.dur, c_extra, c_extra, work, f"{cond_name}_{r_name}")
            if not rec["ok"]:
                print(f"{r_name:20s} | FAILED at {rec['stage']}: {rec.get('stderr','')[:80]}")
                results["conditions"][cond_name][r_name] = rec
                continue
            sc = score_recovery(rec, fn, t_eval, active)
            results["conditions"][cond_name][r_name] = sc
            print(f"{r_name:20s} | {sc['before_mae_ms']:5.1f}/{sc['before_max_ms']:5.1f} ms | "
                  f"{sc['after_mae_ms']:6.1f} ms {sc['after_p90_ms']:5.1f}  {sc['after_max_ms']:5.1f}  "
                  f"{sc['after_bias_ms']:+6.1f}  {sc['head3s_mae_ms']:6.1f}  | {sc['offset_conf']:4.2f}")
        ok_maes = [v["after_mae_ms"] for v in results["conditions"][cond_name].values() if "after_mae_ms" in v]
        if ok_maes:
            print(f"{'CONDITION AVG':20s} | {'':14s} | {float(np.mean(ok_maes)):6.1f} ms  ({len(ok_maes)}/{len(regimes())} locked)")

    # Wrong-take anti-gaming control: video-2 paired with dry_wav from video-1!
    p_wt = subprocess.run([
        AV_SYNC_BIN, "offset", args.video_2, dry_wav,
        "--at", "0.0", "--audio-start", "1.0", "--duration", "24.0",
        "--window", "0.6", "--json", *extra,
    ], capture_output=True, text=True)
    wt_refused = (p_wt.returncode != 0)
    results["wrong_take_refused"] = wt_refused
    print(f"\nWRONG-TAKE CONTROL: {'PASS (refused)' if wt_refused else 'FAIL (false lock!)'}  stdout={p_wt.stdout.strip().splitlines()[-1] if p_wt.stdout.strip() else ''}")
    print(f"Elapsed: {time.time() - t_start:.1f} s  (work_dir={work})")
    if args.json:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
