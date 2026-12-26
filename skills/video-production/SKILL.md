---
name: video-production
description: Load BEFORE cutting, pacing, fading, assembling, or finishing any performance, concert, or narrative video (in any NLE or with ffmpeg). Covers linear-light video fades, cno fade perceptual audio fades, staggered picture/audio tails, editorial pacing and shot selection (opening hook, active motion, serving the text), uncompressed PCM delivery, and fixing upstream in the source project rather than patching renders.
---

# General video production and finishing

NLE-agnostic rules that hold regardless of whether a film is cut in DaVinci
Resolve, another editor, or scripts.

## Fades: linear-light picture S-curve + `cno fade` audio, staggered past black

- **Reels, Shorts, and social clips NEVER fade in.** Start frame 0 at full
  brightness and full audio level (at most a 5–10 ms zero-crossing anti-click
  audio ramp). Only full concert/performance films use a head fade-in.

Default fades look cheap for two separate reasons:

- **Picture (inside the NLE, never a post-render ffmpeg re-encode):** Do video
  fades natively inside the NLE (e.g. DaVinci Resolve's S-curve fade/dissolve
  or a 32-bit float linear-light Fusion gain curve on the tail clip) so the
  project delivers in one render with no separate post-processing pass. Avoid
  linear gamma-encoded opacity drops (`ffmpeg fade=t=out`), which collapse
  early (~19% linear light at 50% code value); use an S-curve in linear /
  color-managed space matched to the music's tempo (5–11 s for slow *Adagio*
  passages, landing on a harmonic cadence, never a rushed 2–3 s drop).
- **Audio (in the Continuo mastering sequence, not post-patched):** Put head and
  tail fades on a **Continuo mastering sequence** (`cno sequence master` +
  `cno region set --fade-in ... --fade-in-shape loudness --fade-out ... --fade-out-shape loudness`)
  and render directly from it (`cno render --sequence Master --region ...`) so
  the fade lives upstream in the `.arc`/`.cno` project and stays true whenever
  the mix changes. Only use standalone `cno fade audio.wav --tail --fade S --shape loudness --out faded.wav`
  when no Continuo project owns the audio. `cno`'s `loudness` shape solves a
  C∞ S-curve directly in perceptual loudness (sones, not dB — zero slope and
  curvature at both ends, half as loud at halfway) and verifies the tail is
  inaudible against masking. Omit `--ease`/`--ease-end` so the default
  `0.50 / 0.50` S-curve runs with no flat linear middle. Note that standalone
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

## Titles and captions

- **One font only: Myriad Pro, plain white only.** Use `MyriadPro-Semibold` /
  `MyriadPro-Regular` in plain white across every title, credit, and caption in
  a video or Reel. Never add accent colors (no gold, yellow, or colored
  emphasis words) and never mix font families or fall back to Georgia/serif.
- **Never add film grain.** Hold dark shadow LUT slopes under `1.0` and apply
  clean temporal noise reduction before the LUT so camera sensor noise never
  reads like added grain.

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
  QuickTime Player document first, render/write to a temp file outside the
  project directory (e.g. in scratch or `/tmp` on the same volume — never leave
  hidden `.tmp` dotfiles inside `Renders/`), atomically `mv -f` onto the target
  path (new inode), and then `open -g`.
- **Grade properly and encode once from the highest-quality master** (see
  `hdr-footage` for HLG/HDR color tags and single-encode rules; `colour-grading`
  for measured grading — neutral whites with zero green cast, lit skin at
  60–70% / 150–180, visually verified on rendered stills before delivery — and
  `frame-noise`).
