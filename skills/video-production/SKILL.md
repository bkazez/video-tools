---
name: video-production
description: Load BEFORE cutting, pacing, fading, assembling, or finishing any performance, concert, or narrative video (in any NLE or with ffmpeg). Covers linear-light video fades, cno fade perceptual audio fades, staggered picture/audio tails, editorial pacing and shot selection (opening hook, active motion, serving the text), uncompressed PCM delivery, and fixing upstream in the source project rather than patching renders.
---

# General video production and finishing

NLE-agnostic rules that hold regardless of whether a film is cut in DaVinci
Resolve, another editor, or scripts.

## Fades: linear-light picture S-curve + `cno fade` audio, staggered past black

- **Reels, Shorts, and social clips NEVER fade in and NEVER open with dead air.**
  Start frame 0 at full brightness and trim the opening right to the first
  audible musical or vocal onset (`<= 50 ms` pre-onset, at most a 5–10 ms
  zero-crossing anti-click audio ramp; `bin/social-reel` fails loud if leading
  silence exceeds `150 ms`). Only full concert/performance films use a head
  fade-in.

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
  `MyriadPro-Regular` in plain white (`#FFFFFF` + neutral black shadow/scrim
  only) across every title, credit, and caption in a video or Reel. Never add
  accent colors (no gold, yellow, or colored emphasis words) and never mix font
  families or fall back to Georgia/serif.
- **Equal-size, lighter-weight translations.** Render bilingual translations at
  the **exact same font size** as the primary lyric/title line, differentiated
  purely by **lighter font weight** (`MyriadPro-Light` / `MyriadPro-LightIt`
  or `MyriadVariableConcept` Light / Light Italic vs `Semibold` primary) —
  never shrink the translation font size.
- **Never add film grain.** Hold dark shadow LUT slopes under `1.0` and apply
  2-stage 10-bit adaptive temporal `atadenoise` (never `hqdn3d` IIR smearing)
  before any virtual pan so camera sensor noise never reads like added grain.

## Deterministic Reel pipeline (`bin/social-reel`)

For every social-media Reel, drive the build through `~/Projects/video-tools/bin/social-reel SPEC.json`
instead of ad-hoc scripts. It deterministically enforces every house rule before
and after encoding:

- Zero head fade-in (`head_fade_in_s = 0.0`, frame 0 at 100% brightness, 6 ms
  zero-crossing audio anti-click ramp only).
- Plain-white Myriad Pro captions with equal-size lighter-weight translations,
  checked against the font's OpenType `cmap` (failing loud on any missing
  `.notdef` tofu glyph such as `U+2026` `…` in `MyriadVariableConcept`),
  pixel-checked for achromatic RGB and IG Reels safe zones (`x ∈ [90..940]`,
  `y ∈ [210..1480]`) before encoding.
- Honest grade LUT check via `build-grade-lut` (dark shadow slope `< 1.0`,
  zero green cast or underexposed skin) + 2-stage 10-bit `atadenoise` applied
  on a static enclosing crop before any C∞ smootherstep virtual pan, single-pass
  from original camera footage.
- **NEVER use `--trim` band-aids on `cno render`.** Ensemble balance belongs
  100% in `cno goal` (e.g. `under_lead_phon` / `--lead-phon`) + `cno mix`,
  never patched with ad-hoc `--trim` flags during export. If `cno goal` +
  `cno mix` cannot express or reach a requested balance, report the upstream
  gap rather than hiding it behind `--trim`.
- **Real Continuo project Master region (`audio.continuo`):** Commit the mix
  goal and Master sequence Reel region (`--fade-in 0.006 --fade-in-shape linear
  --fade-out <S> --fade-out-shape loudness`) directly in the real `.cno`/`.arc`
  project and have `bin/social-reel` render that Master region directly
  (`audio.continuo.{project, sequence: "Master", region}`) — never clone `.cno`
  projects into `/tmp` or post-patch standalone fades on orphan WAVs. Enforces
  constant gain only (never manual fader rides), zero leading dead air
  (`<= 150 ms` hard gate, target `<= 50 ms`), `-1.0 dBTP` peak guard, native
  tail fade verification (`cno fade --tail` exit 0), and 16-bit linear-light
  C∞ smootherstep picture fade-out staggered past black.
- Automated post-encode verification (`ffprobe` `bt709`/`yuv420p`/`9:16`/`+faststart`,
  `ebur128`, `frame-noise` clean thresholds) and atomic new-inode delivery.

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
