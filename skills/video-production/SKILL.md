---
name: video-production
description: Load BEFORE cutting, pacing, fading, assembling, or finishing any performance, concert, or narrative video (in any NLE or with ffmpeg). Covers linear-light video fades, cno fade perceptual audio fades, staggered picture/audio tails, editorial pacing and shot selection (opening hook, active motion, serving the text), uncompressed PCM delivery, and fixing upstream in the source project rather than patching renders.
---

# General video production and finishing

NLE-agnostic rules that hold regardless of whether a film is cut in DaVinci
Resolve, another editor, or scripts.

## Fades: linear-light picture S-curve + `cno fade` audio, staggered past black

Default fades look cheap for two separate reasons:

- **Picture:** `ffmpeg fade=t=out` and linear opacity fade in gamma-encoded
  Rec.709, where 50% code value is already ~19% linear light (`0.5^2.4`), so the
  image collapses early and reads like someone yanked a dimmer. Fade in **linear
  light** with a smooth cosine S-curve (`g = 0.5 * (1 + cos(pi * u))`, applied
  via `L = (v/255)^2.4`, `v_out = (L * g)^(1/2.4) * 255`) — it eases out
  imperceptibly, glides evenly through the midtones, and feathers softly into
  black. Match duration to the music's tempo and land on a real harmonic cadence
  (5–8 s for slow *Adagio* passages; never a rushed 2–3 s drop).
- **Audio:** Prefer **`cno fade`** over an NLE's or `ffmpeg`'s gain curves:

      cno fade audio.wav --tail --fade 7.5 --shape loudness --ease 0.25 --ease-end 0.35 --out faded.wav

  `cno fade`'s `loudness` shape solves the curve against the material's own
  measured loudness contour (slow start, steady perceptual fall, slow arrival at
  silence) and verifies the tail is inaudible against masking. Note that
  `cno fade` exits `1` whenever the *input* boundary was audible (gating mode),
  even after writing `--out`; verify the written file with `cno fade faded.wav`
  (exit `0`).
- **Stagger audio ~1 s past black:** let picture finish its fade ~1 s before
  audio reaches silence so hall resonance decays naturally in darkness.

## Editorial craft: serve the text and pick the most interesting shot at all times

- **Hook immediately.** Never open on seconds of silence or a turned-away head.
  Start in motion ~0.8–1.0 s before the first musical attack, and establish the
  primary performer early enough to catch their breath and anticipation before
  the first note.
- **Communicate the text and drama.** A cutaway's facial expression and physical
  energy must match what is being sung or played — never drop a smiling or
  page-turning clip under grave text.
- **No static or dead cutaways.** Prefer active musical moments — hands shifting
  manuals, feet on organ pedals, eye connection between performers, sustained
  expressive movement — over locked-off, motionless shots. A brief gesture
  followed by two seconds of stillness reads as static; cut into the motion and
  cut out before it stalls.
- **Cut clean of lip-sync breaks.** When a donor vocal angle diverges on a
  consonant closure or breath, hold through the last synced vowel and cut
  ~150–200 ms before the mismatch, never a full second early.

## Audio delivery and upstream fixes

- **Uncompressed PCM audio.** Deliver 24-bit 48 kHz PCM (`pcm_s24le`), never
  lossy AAC on hall recordings: 320 kbps AAC leaves perceptual-codec residual
  ~26 dB under reverb tails. Verify every output with `ffprobe` (`codec_name`
  starts with `pcm_`).
- **Fix the source project, not the output.** Quiet renders, clipped tails, bad
  names, or loudness targets belong in the mixing/mastering project (limiter
  threshold, region bounds), never in post-patched orphan copies beside `Mixes/`.
- **Encode once from the highest-quality master** (see `hdr-footage` for HLG/HDR
  color tags and single-encode rules; `colour-grading` for measured grading and
  `frame-noise`).
