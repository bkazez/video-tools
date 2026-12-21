# Video

Notes for working on picture, as MIXING.md is for sound.

## Resolve's API

- `TimelineItem.GetLeftOffset()` returns **timeline frames, not clip frames**.
  A clip with an FPS override — 50 fps S&Q footage in a 25 fps timeline —
  reports half the number its own rate would give, so dividing by the clip's
  FPS reads every source in-point at half its real value.
- `AppendToTimeline` honours `startFrame` on video and **ignores it on audio**.
  A film that must open past the talking at the head of a take gets there by
  rendering the audio already trimmed, not by trimming it in the timeline.

## Stacking angles, one per track

This is what Resolve itself builds: opening a multicam clip in a timeline
"replaces the contents of the Timeline with a vertical stack of superimposed
angles, one per track, each of which is offset from the beginning of the
Timeline to align with one another"
([manual, Opening and Altering Multicam Clips](https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part1039.htm)).
Build a multi-angle edit that way rather than as one row of cuts:

- **One angle per track, highest track wins.** A shot is revealed by blading or
  disabling the tracks above it, not by moving anything, so lengthening or
  deleting a shot cannot open a hole under it.
- **The angle whose sync is still in doubt is ONE clip spanning the whole film,
  on the lowest track.** One clip is nudged once — select it and use `,` and
  `.`, the same keys the manual gives for sliding an angle inside a multicam
  clip — where several cuts of it have to be dragged into agreement one at a
  time. On the bottom it doubles as the fallback: any second no other angle
  covers shows it instead of black.
- **Name the tracks.** In a multicam clip the track name *is* the angle name;
  in a stack it is the only label that says which camera a row is.
- Resolve's scripting API has no multicam-clip constructor (`README.txt` under
  `Developer/Scripting` lists none), so a built project gets the stack and not
  the multicam clip. Converting one afterwards is by hand in the Media Pool.

## Checking a camera offset without camera audio

A roll has ONE constant. If the camera ran continuously across several takes,
then for every take on it

    camera clock - recorder clock = region start - measured offset

is the same number, so N takes give N estimates of one value and a wrong one is
visible without any further measurement. On a session where five takes agreed
inside 0.2 s, a sixth alignment 1.4 s out was a stale duplicate timeline, and
two hours went into measuring what that comparison answers in a minute.

Do that first. Only then reach for `motion-sync`, and read what it says about
itself: it refines a guess inside a few seconds and returns a confident wrong
answer over a whole clip. Correlating picture motion against loudness over a
wide search is the mistake it is warning about -- on legato singing it peaked
2.6 s from the truth with r = 0.09, while the same tool given a 6 s window
landed 0.24 s away with r = 0.21.

## Putting a timing curve into Resolve

Resolve's scripting API exposes `RetimeProcess` -- which interpolation a retime
uses -- and nothing that sets a speed or a retime keyframe. The way in is a
Fusion composition: `TimelineItem.ImportFusionComp(path)` takes a `.comp` as
text, so a curve with a keyframe per frame can be written and pushed.

    MediaIn1 -> TimeStretcher1 -> MediaOut1

with `TimeStretcher1.SourceTime` driven by a `BezierSpline` whose `KeyFrames`
are `[comp frame] = { source frame, Flags = { Linear = true } }`.

**Fusion runs the clip's comp at `MEDIA_SRC_FRAME_RATE`, not the timeline rate.**
A 50 fps S&Q clip on a 25 fps timeline has `RenderRange = { 0, 3558 }` for a
1780-frame timeline clip, and `MEDIA_START_FRAME = -1757` (so comp frame 0 is
source frame 1757). Writing `RenderRange` and keyframes at the timeline rate
(`0..1779`) ran the first half at 2x speed and left the second half with no
keyframes, which is why earlier comps froze halfway through the shot regardless
of keyframe density.

`fusion-retime` now exports a fresh native comp from the clip (`AddFusionComp()`
+ `ExportFusionComp()`), reads `RenderRange`, `GlobalRange`,
`MEDIA_SRC_FRAME_RATE` and `MEDIA_START_FRAME`, splices `TimeStretcher1` into
the native `MediaIn1 -> MediaOut1` graph, and evaluates `SourceTime =
donor_real_seconds * src_fps + MEDIA_START_FRAME` across the full native
`RenderRange`. On 50 fps S&Q footage this hits the exact captured frame (0-frame
error at 50 fps / 10 ms precision) with zero freezes and no intermediate encode,
so the grade runs directly on the camera original.

Why bother, when ffmpeg can render a retimed file: the clip on the timeline
stays the camera's own media, so the grade runs on the original instead of on
an H.264 intermediate, and the curve is visible in the Fusion page. Rendering
cost nothing measurable -- 212 s of timeline took 19 s with the comp against 25
s without.

**Check a retime for freezes, always, and give the check a control.** A frozen
stretch is invisible in a spot check -- four frames sampled across it looked
different to the eye and were numerically identical -- and a threshold picked
without a control is worthless: on this dark picture a plain one called 30 s of
ordinary motion a freeze. Compare frame to frame against the shot's own median
difference, and run the same measure over an unretimed clip to see it come back
clean.

**Get the comp's shape by exporting one, never by guessing it:** add a comp with
`AddFusionComp()`, `ExportFusionComp(path, 1)`, and edit what comes out.
**Verify by rendering**, not with a still grab: `GrabStill` takes the current
clip rather than the playhead, so it will happily report a different shot
entirely -- here it returned the keys while the question was about the closeup.

## A global alignment is not lip sync

`arc warp` puts two takes on one clock and is right on average: across a 70 s
shot its median error at syllable onsets was 7 ms. It was also 218 ms wrong at
the worst one, which is five frames of lips out of step, and an average is no
defence against that.

So measure the thing that matters -- the timing AT every consonant, lip
closure, and formant transition, not the average -- and lock the map to it.
`warp-refine` computes a 5 ms log-mel spectrogram (24 bands, 200-6000 Hz) on
both unprocessed vocal spots, builds a multi-scale cross-correlation surface
(0.30 s consonant-sharp + 0.60 s phrase-stable), and solves a speed-regularised
Viterbi DP path with parabolic sub-frame refinement. On legato Fauré
(T11 -> T22), warping T11's own audio along the exact resulting curve verifies
`median = 0.0 ms`, `p90 = 13.5 ms` (a third of a 25 fps frame) across all sharp
articulation windows, including 100-140 ms shifts across phrase breaths that
sparse splines rejected. `--verify-audio OUT.wav` writes that exact stereo
L=reference / R=warped-query listening check.

Feed it the spot with its channel bypassed. A de-esser attenuates exactly the
sibilance and consonant transitions this tracks, and on this session the
processed stem nulled only 0.6 dB under the raw one.

## Autonomous picture/audio sync (`av-sync`)

Audio-to-audio warping (`cno warp` + `warp-refine`) aligns two takes' vocal
tracks, but legato vowels and subtle articulatory differences between takes can
still leave 20-40 ms local lip-sync swings -- and silent S&Q clips have no
camera audio to measure their constant offset.

`av-sync` uses Apple Vision face tracking (Neural Engine) + SyncNet v2 (PyTorch
MPS, 100 Hz audio embeddings, native 25-50 fps video stride, parabolic sub-frame
refinement) to close the visual-audio loop directly:

    # 1) Measure constant camera offset on a silent S&Q clip (refuses low confidence)
    av-sync offset Video/C0485.MP4 raw-t11.wav --at 223.8 --capture-fps 50 --log-lift --acoustic church

    # 2) Visually refine an audio warp map directly against target vocal audio
    av-sync refine --warp warp-viterbi.json --clip Video/C0485.MP4 --offset 223.715 \
                   --audio raw-t22.wav --from 9.39 --to 80.6 --capture-fps 50 \
                   --log-lift --acoustic church --out warp-avsync.json

    # 3) Audit a rendered video globally, per 5 s & 2 s window (+ freeze check)
    av-sync verify render.mov --audio raw-t22.wav --audio-start 9.39 --acoustic church --check-freezes

Benchmarked on hardware-synced Sony ZV-E10M2 singing clips across 21 planted
offsets (0 to +-600 ms) plus a wrong-take control:

- `motion-sync`: 379 ms MAE (fails on legato singing).
- `Synchformer` (LRS3): fails on accompanied classical singing (pegs +-2 s endpoints).
- `av-sync` (SyncNet v2 + Vision): **+-0.4 ms** repeatability on front shots
  (conf 0.9-2.0), cleanly rejects wrong takes (conf 0.27) and 68-deg profiles
  (conf 0.07-0.12) rather than hallucinating an offset.
- Calibrated zero-point (`--acoustic {dry,room,church}`): room reverberation
  smears SyncNet's 20-MFCC energy centroid later. With the default adaptive
  audio front-end (`clean_audio_for_syncnet`), calibrated zero-points are
  **+23.0 ms** (`dry`: close studio vocal mic, 48 kHz GCC-PHAT locked),
  **+47.0 ms** (`room`: resonant room / camera mic), and **+65.0 ms** (`church`:
  long-RT60 hall, verified via Vision `innerLips` bilabial closure lag against
  hardware-synced ground truth); raw (`--no-clean-audio`) uses +18 / +43 / +65 ms.
  Using `dry` on a church recording pushed every consonant ~45-80 ms late even
  while 5 s windows reported PASS.
- `av-sync verify` audits both 5 s and 2 s sliding windows so a single-word or
  phrase-entry error cannot hide inside a 5 s average.
- **Retime-corruption torture benchmark (`benchmarks/av_sync_torture.py`)**:
  physically resamples hardware-synced legato singing footage along four known
  corruption curves (`clean_0ms`, `global_120_rubato` +-70 ms / 12 s,
  `phrase_entry_jump` 190 ms step across a rest, `fast_legato_wobble` +-65 ms /
  6 s) plus a `wrong_take_control`, under BOTH `dry_studio` and an adversarial
  `organ_church_3.2s` track (real sustained pipe organ mixed at 0 dB equal RMS
  to voice + 3.2 s church reverb tail). Five upgrades driven by this benchmark:
  1. Adaptive `clean_audio_for_syncnet` (zero-phase 210 Hz HP + symmetric 0.6 s
     percentile drone subtraction + reverb-floor-scaled causal dereverb) boosts
     SyncNet confidence +24-95% across all 7 tested recordings.
  2. Video-only lip-embedding velocity weighting in `offset` prevents long
     silent organ/piano intros from diluting confidence without risking
     wrong-take false locks.
  3. Boundary-masked vectorized Gaussian cost surface eliminates frozen-frame
     clamping spikes at clip start/end.
  4. Norm-preserving embedding interpolation (`interp_embeddings`) eliminates
     half-frame L2 shrinkage bias and 10 ms audio quantization jitter.
  5. 2-pass coarse-to-fine Huber Viterbi (wide 0.85 s Gaussian + +-240 ms search
     followed by high-confidence fine 0.42 s pass) recovers 190 ms phrase-entry
     jumps without destabilizing clean footage.
- **Measured recovery (Before -> After MAE, 16/16 locked, 2/2 wrong-take refused)**:
  - Song 1 (`gt_front_1`, legato) `dry_studio`: `clean_0ms` 10.2 ms,
    `global_120_rubato` 124.3 -> 21.8 ms, `phrase_entry_jump` 111.8 -> 16.2 ms
    (baseline `f0c9c2a` was 50.5 ms), `fast_legato_wobble` 40.7 -> 36.0 ms.
  - Song 1 `organ_church_3.2s`: `clean_0ms` FAILED -> 18.8 ms,
    `global_120_rubato` FAILED -> 25.6 ms, `phrase_entry_jump` 59.5 -> 49.0 ms
    (max 191.5 -> 107.7 ms), `fast_legato_wobble` 40.7 -> 39.2 ms.
  - Held-out Song 2 (`gt_front_2`, ultra-legato w/ 13 s piano intro):
    `dry_studio` avg **18.8 ms** (`clean_0ms` 4.5 ms, `global_120_rubato`
    117.4 -> 17.7 ms); `organ_church_3.2s` avg **22.2 ms** (`clean_0ms` 20.7 ms,
    `global_120_rubato` 117.4 -> 19.0 ms, `phrase_entry_jump` 23.1 ms,
    `fast_legato_wobble` 42.5 -> 25.8 ms).
