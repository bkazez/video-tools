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

      cno fade audio.wav --tail --fade 7.5 --shape loudness --out faded.wav

  `cno fade`'s `loudness` shape solves a C∞ S-curve directly in perceptual
  loudness (sones, not dB) against the material's own measured loudness contour
  (zero slope and curvature at both ends, half as loud at halfway) and verifies
  the tail is inaudible against masking. Omit `--ease`/`--ease-end` so the
  default `0.50 / 0.50` S-curve runs with no flat linear middle (or pass a pair
  summing to `1.0`, e.g. `--ease 0.40 --ease-end 0.60`, for a longer feather). Note that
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
- **Survey candidate B-roll densely and gate with `shot-interest`.** Run
  `~/Projects/video-tools/bin/shot-interest CLIP --capture-fps 50 --scan --window 3.0`
  before choosing any cutaway (never sort by lowest motion, and never judge by
  12 coarse frames across a long clip). `shot-interest` measures gradient-
  normalized optical displacement and net 0.8 s pose travel so grain and tiny
  high-contrast edge jitter do not fool it. Reject any cutaway that scores
  `STATIC` or weak `MODERATE` — pick `ACTIVE` shots (`interest >= 1.25`,
  `v_peak >= 1.40`; aim for `v_peak >= 2.0` on dramatic moments) and verify visually.
- **No static or dead cutaways.** Prefer active musical moments — hands shifting
  manuals, eye connection between performers, sustained expressive movement —
  over locked-off, motionless shots. A brief gesture followed by two seconds of
  stillness reads as static; cut into the motion and cut out before it stalls.
- **Lock physical gestures to harmonic downbeats, not raw RMS jumps.** A strong
  head kick, upward surge, or chord strike must land ON a stressed downbeat and
  harmonic change (e.g., dominant-to-tonic resolution + organ/accompaniment bass
  arrival), never on an unstressed pickup syllable (anacrusis). Raw dB jumps
  after a breath always fire on the pickup word because silence precedes it;
  measure **chroma/harmonic flux and bass/accompaniment onset** (not just
  broadband RMS) to find the real downbeat, let the visual wind-up sit on the
  pickup, and land the gesture's peak snap on the harmonic downbeat.
- **Verify auxiliary instruments are sounding before cutting to them.** Before
  showing pedals, a secondary manual, or another player, check the audio
  spectrum (e.g. 50–185 Hz for organ pedals) to confirm that instrument is
  actually playing in those exact bars and that its visible rhythm matches.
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
- **Never overwrite an open `.mov`/`.mp4` in place.** `ffmpeg -y target.mov`
  truncates the existing inode in place; if QuickTime Player already has that
  file open, it keeps the old cached `moov` chunk table against the new bytes
  and plays H.264 video packets as PCM static. Always close any matching
  QuickTime Player document first, write to a sibling `.tmp.mov`, atomically
  `mv -f` onto the target path (new inode), and then `open -g`.
- **Encode once from the highest-quality master** (see `hdr-footage` for HLG/HDR
  color tags and single-encode rules; `colour-grading` for measured grading and
  `frame-noise`).
