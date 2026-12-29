---
name: video-production
description: Load BEFORE cutting, pacing, fading, assembling, or finishing any performance, concert, or narrative video (in any NLE or with ffmpeg). Covers linear-light video fades, cno fade perceptual audio fades, staggered picture/audio tails, editorial pacing and shot selection (opening hook, active motion, serving the text), uncompressed PCM delivery, and fixing upstream in the source project rather than patching renders.
---

# General video production and finishing

NLE-agnostic rules that hold regardless of whether a film is cut in DaVinci
Resolve, another editor, or scripts.

## Fades: linear-light picture S-curve + `cno fade` audio, staggered past black

- **Never default to a head fade-in on any video (Reels, Shorts, or concert/performance videos).**
  Start frame 0 at full brightness by default; add a picture fade-in only when Ben explicitly asks for one.
  Reels, Shorts, and social clips also NEVER open with dead air — trim the opening right to the first
  audible musical or vocal onset (`<= 50 ms` pre-onset, at most a 5–10 ms
  zero-crossing anti-click audio ramp; `cno video export --profile reels` fails
  loud if leading silence exceeds `150 ms`).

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

- **Hook immediately — start fast with the music on YouTube too.** Never open
  on seconds of dead pre-roll, silence, stage setup, or a turned-away head.
  For YouTube concert videos — especially fast, upbeat, or comic pieces — trim
  pre-roll tightly into the music's first attack; you may keep a single brief
  expressive visual beat (such as a performer's smile or eye contact right
  before the downbeat) when it sets up the piece, and establish the primary
  performer early enough to catch their breath before the first note.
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
- **Zero NR by default — do not jack up color/exposure and hide noise behind NR.**
  Grade natively in float32 from camera log (`S-Log3 / S-Gamut3.Cine` -> scene-linear
  WB + conservative honest exposure + highlight roll-off + video-black toe -> ONE
  Rec.709 ODT; never stack a Rec.709 curve LUT on top of an already-baked `LC-709`
  LUT). Hold dark shadow slopes under `1.0` with proper video black (`~14–16/255`,
  never crushed `< 10` or washed milky grey `> 28`) and keep peak channel gain
  conservative (`<= 2.5x`, warn `> 1.8x`). Never add film grain, never use `hqdn3d`,
  and leave temporal NR OFF by default (`--denoise` is opt-in only and strictly
  capped at gentle `s <= 5`, `0b <= 0.08` — never `s=11`/`15`/`17` which tears
  moving faces into ghost speckles). Encode dark concert footage with `-crf 14` +
  `aq-mode=3`.

## Deterministic broadcast & Reel pipeline (`cno video`)

For every social-media Reel and broadcast export, drive the build natively through
`cno video` inside the real `.cno` project instead of standalone scripts:

```bash
cno video log set PROJ.cno CAM.MP4 --log slog3-sgamut3cine
cno video grade solve PROJ.cno CAM.MP4 --name main
cno video grade check PROJ.cno main
cno video seq PROJ.cno new reel --fps 25 --size 3840x2160
cno video seq PROJ.cno bind reel --sequence Master --region "Song (Reel)"
cno video seq PROJ.cno fade reel --start 26.0 --end 28.5
cno video cut PROJ.cno reel add --picture CAM.MP4 --start 0 --end 30 --in 12.5 --grade main
cno video frame PROJ.cno reel #1 --aspect vertical --keyframes '[{"t":0,"x":760,"y":240,"w":864},{"t":10,"x":1740,"y":0,"w":1215}]'
cno video sub PROJ.cno reel add --start 0.5 --end 3.5 --text "O kindeke teer," --translation "O tender child,"
cno video export PROJ.cno reel --profile reels --verify --out reel.mp4
```

`cno video` deterministically enforces every house rule before and after encoding:

- **Broadcast scene-referred float32 log processing:** `cno video grade solve`
  applies scene-linear white balance before highlight roll-off and ONE Rec.709
  ODT, baked into a 65³ `.cube` applied in `gbrpf32le` (32-bit float). Refuses
  re-grading delivery copies when a camera original exists.
- **Crushed-black, washed-black, gain-ceiling, and noise-introduced gates:**
  `cno video grade check` and `cno video export --verify` gate dark shadow slope
  `< 1.0`, peak channel gain `<= 2.5x` (warn `> 1.8x`), LUT video-black toe
  (`16 -> >= 12/255`, `0 -> <= 20/255`), delivered shadow clipping (`p1 >= 10/255`,
  `Y <= 4` fraction `<= 2%`), washed blacks, and source-vs-delivered luma & chroma
  noise introduced (`< 0.50%`).
- **Zero NR by default & dark-scene AQ:** Runs zero temporal NR by default; opt-in
  `--denoise` runs single-stage gentle `atadenoise` (`s <= 5`, `0b <= 0.08`) on the
  static enclosing crop before float32 LUT and subpixel C∞ smootherstep fluid-head
  `--keyframes` (`zoompan`), rejecting `hqdn3d`, film grain, and heavy `s > 7`
  face-tearing temporal NR; H.264 defaults to `-crf 14` with `-x264-params aq-mode=3`.
- **Zero head fade-in & direct Master sequence region audio:** Frame 0 starts at
  100% brightness (`--fade-in > 0` refused on Reels). `cno video seq bind --sequence Master --region NAME`
  renders read-only directly from the real `.cno` project (zero `/tmp` clones,
  zero `--trim` band-aids — balance belongs in `cno goal` + `cno mix`). Enforces
  `<= 150 ms` leading-silence gate, `<= -1.0 dBTP` true peak, native `cno fade`
  tail verification, and 16-bit linear-light C∞ smootherstep picture fade-out
  staggered `>= 0.5 s` past black.
- **Plain-white Myriad Pro captions with OpenType `cmap` & safe-zone gates:**
  Native CoreText/CoreGraphics PNG overlays with neutral black smoothstep scrim,
  equal-size lighter-weight translations (`--translation`), OpenType `cmap`
  verification (failing loud on any missing `.notdef` tofu glyph such as `U+2026`),
  pixel-exact achromatic RGB check, and IG Reels safe-zone gate (`x ∈ [90..940]`,
  `y ∈ [250..1480]`) before encoding.
- **Post-encode verification & atomic delivery:** Checks `+faststart` (`moov`
  before `mdat`), `bt709`/`yuv420p`/`tv`/`9:16`, zero leading black frames,
  shadows, and noise on a same-volume staging file, then atomically renames
  onto `--out` (fresh inode; failed gates leave any existing file untouched).

## Audio delivery, standard render sets, and upstream fixes

- **Standard deliverables for every video: YouTube (highest quality) + Instagram (highest quality) — never duplicate `.mov` and `.mp4` of the same cut.**
  Configure every video project with `cno render-set video-defaults PROJ.cno --vseq NAME --out DIR`
  (or `--kind youtube` and `--kind instagram` individually):
  - **YouTube (`--kind youtube`):** single highest-quality horizontal `.mov` (native 4K when the `vseq` is 4K, H.264 `-crf 14` `preset=medium`, uncompressed 24-bit 48 kHz PCM `pcm_s24le`, `--verify`, `-14 LUFS / -1.0 dBTP` guard).
  - **Instagram (`--kind instagram`):** single highest-quality vertical 9:16 `1080x1920` `.mp4` (H.264 `-crf 14` `preset=medium`, 320 kbps 48 kHz AAC, `+faststart`, `major_brand=isom`, `--burn`, `--verify`, `-14 LUFS / -1.0 dBTP` guard).
  Never export both a `.mov` and a `.mp4` copy of the same deliverable.
- **Uncompressed PCM audio on horizontal masters.** Deliver 24-bit 48 kHz PCM (`pcm_s24le`), never
  lossy AAC on YouTube/hall masters: 320 kbps AAC leaves perceptual-codec residual
  ~26 dB under reverb tails. Verify every `.mov` master with `ffprobe` (`codec_name`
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
