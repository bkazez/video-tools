---
name: colour-grading
description: Load BEFORE grading footage — building a look, fixing a dark or flat picture, deciding a tone curve, judging whether a grade is working, or correcting a colour cast. Also load when a task mentions log footage looking flat, lifted blacks, crushed shadows, grain or noise appearing after a grade, skin tones, white balance, a white that is not white, a LUT, or applying a grade across a whole project.
---

# Grading from measurements, not from taste alone

A grade argued about in words goes round in circles. A grade with numbers
attached converges, because "too dark" becomes "the subject sits at 26% and
should be at 60-70%". Measure, design a curve against the measurement, verify
the measurement moved, then look.

## Measure the picture first, and say where things sit

Sample frames across the clips that matter, convert them the way the project
will (the log-to-Rec.709 transform, not raw), and take percentiles of luma
0-255 plus the level of the things you care about:

    ffmpeg -ss T -i CLIP -vframes 1 \
      -vf "scale=960:540,format=gbrpf32le,lut3d=<log-to-709>,format=rgb24" \
      -f rawvideo -

Then per frame: `Y = 0.2126R + 0.7152G + 0.0722B`, and report p1 / p50 / p90 /
p99 / peak, plus the median of a background patch and the 92nd percentile of the
subject region.

The numbers that decide the grade:

| what | where it belongs |
|---|---|
| lit skin | 60-70% (150-180 of 255) |
| the top 1% of the frame | 90%+ if anything is meant to read as bright |
| video black | around 16, not 0 — crushing below that throws away shadow detail |

A log conversion LUT deliberately leaves headroom: it is a *starting point*, not
a look. A picture whose peak never exceeds 50% has simply never been graded, and
that is the common case — not an exposure problem.

## Is the white white, and is the cast the light or the framing

    bin/frame-balance Video/C0485.MP4 --at 30 --gain 1.606

A cast survives an eye check in both directions: a warm room is *supposed* to look
warm, so "it looks fine" hides a real cast, and a corrected shot reads as cold to
anyone who has been staring at the uncorrected one. So measure the brightest
near-neutral patch in the frame — a white shirt, a lit page, plaster — and read its
R:G:B. The per-channel gain that lands it at R = G = B is the correction, and
because a constant multiply in a gamma-encoded space is a constant multiply in
linear light, it neutralises at every level, not just at the patch.

**Then check it against skin before you believe it.** A white-patch reading is only
as good as the patch: tighten the framing and the brightest neutral thing changes
from the page to the shirt, and the "cast" moves with it. Skin is the same object
in every shot of the same person, so compare its R/G and B/G between the shots in
question. If skin agrees and the patch disagrees, the difference was framing and
one trim serves both. If skin disagrees too, the light really moved and each group
of clips needs its own number. On one session the patch said the two pieces were
4-5% apart and skin confirmed it at +4.8% R/G and -8.5% B/G — different light, two
trims, and after them the skin gap closed to within the take-to-take scatter.

**A white balance is a look decision as much as a correction.** Neutralising the
illuminant also cools everything that was warm because the light was warm. Leaving
1-2% of the original bias is usually right in a warm room: the white reads white
and the stone still reads warm.

## Where skin actually is, and why the obvious mask is not it

Skin is the measurement that decides a grade, so identify it carefully:

- **A hue-range mask biases the very ratio you are judging.** Selecting pixels with
  `R/G > 1.3` guarantees a median above 1.3, so the number cannot tell you the skin
  was not that red. It happened to agree with a hand-picked patch on one session
  (1.72 against 1.73), which is luck, not validation.
- **"The brightest coloured pixels" is not the face in a dark interior.** The lit
  page was brighter than his cheek, so that mask read paper and reported R/G 1.26.
  The face sat *below* the frame's 85th percentile.
- **Hand-pick a patch once and check the automatic mask against it.** Forehead and
  cheek, a few hundred thousand pixels, on one frame. Then trust the mask.
- **Measure the graded result on the same pixels as the source.** Take the mask from
  the ungraded frame and index both with it, so nothing shifts because a threshold
  moved.
- **A pixel diff cannot be the control that a grade landed.** Resolve's
  `Project.ExportCurrentFrameAsStill` is not repeatable: two exports of the same
  timecode with nothing changed between them differ by mean 3.0 and max 33 levels
  over the frame, because temporal noise reduction has not settled the same way.
  Medians over large patches survive it and are what to compare; and to be sure a
  correction reached the pipeline at all, toggle its node with `SetNodeEnabled` and
  export the same frame both ways.

Lit skin wants 60-70% of full, and R/G about 1.29-1.40 with B/G 0.83-0.87 — the
ColorChecker skin patches in sRGB, which is a defensible target when there is no
chart in the shot.

## Design the curve against those numbers

    bin/build-grade-lut --wb 0.919,1,1.009 --sat 0.94 \
      --point 0:0 --point 8:7 --point 32:52 --point 63:128 --point 100:192 \
      --point 170:246 --point 232:254 --point 255:255 \
      --probe "109,63,52:cheek" --probe "119,109,108:shirt" --out grade.cube

White balance first as a per-channel gain, then one monotone curve on all three
channels, then saturation about luma. The tool prints the slope table and what the
grade does to each measured colour you pass as a `--probe`, which is the whole
argument for the control points you chose.

**Control points are channel values, not luma values.** This is the mistake to
avoid: a point of `90:158` does not put a colour whose *luma* is 90 at 158. For
saturated skin — R 98, G 56, B 41 — luma is dominated by green at 0.7152, so what
sets skin's brightness is where the curve takes **56**, and its red channel rides
the curve somewhere else entirely. A first pass designed in luma terms landed skin
at 39% while claiming 62%. Work out the channel values of the thing you care about,
put the control points there, and let a `--probe` confirm the luma that comes out.

**The shoulder desaturates skin for free**, which is usually welcome: skin's red
channel sits high enough to be compressed while its green is still on the steep
part, so R/G falls. On one grade that took captured skin from R/G 1.73 to 1.28
without any hue tool at all — with saturation only trimmed to 0.94.

Keep the curve monotone (Fritsch-Carlson tangents) so it cannot ring between points
and invert a gradient, and verify by re-measuring the same frames through it.

**Never fix skin by desaturating it. Skin is blue-STARVED, and desaturation adds
blue.** Both ratios move toward 1 together, so a desaturation sized to bring R/G
down to the ColorChecker range drags B/G *up* out of it — and that reads as dead,
whatever the red is doing. Measured on a session whose voice angle sat at
R/G 1.607 B/G 0.798: a warm-pixel desaturation landed 1.360/0.921, inside the
range on red and 6% over it on blue, and Ben rejected it on sight — "the skin tone
looks very dead ... it def needs warmth". The fix is a fixed three-channel GAIN on
the same membership, derived from the target pair, which brings blue down with
red: 1.442/0.814, luma untouched. Derive the gain from the target rather than
typing it, so the target is the only knob:

    g = [rg / (R/G), 1, bg / (B/G)]          # rg, bg = where skin should land
    g *= luma(v) / luma(v * g)               # and luma does not move

The shoulder paragraph above is the same fact from the other side: a curve lowers
R/G because it compresses red while green is still climbing, which is why it does
not cost the blue.

## Measure the noise every time, before and after — this is not optional

    bin/frame-noise source.MP4 --at 100
    bin/frame-noise source.MP4 graded.mov --at 100     # the ratio, in one run

Every grade gets a noise number alongside its level numbers, for the ungraded
conversion and for the grade, as a ratio. A grade is not finished until that
ratio is stated. Skipping it is how a grade ships that measures beautifully and
looks like static — it happened on this session and Ben caught it, not the
measurements, because the measurements were not taken.

**Measure across frames, not across pixels.** The old recipe here was
`std(diff(patch))` over one frame, which cannot tell noise from texture: point it
at out-of-focus stone and it reports the stone. `frame-noise` takes the
per-pixel standard deviation over ~16 consecutive frames instead, so static
detail contributes nothing and only what actually flickers is counted. It also
prints a grid over the whole frame, because noise is level-dependent and one
number never covers a picture.

## The trap: lifting shadows lifts the noise with them

**The local slope of the curve at a level is the noise gain at that level — multiplied by `--wb` and any upstream Fusion gain.** A curve whose green slope is `2.0` behind a `1.7×` blue white-balance boost amplifies blue chroma noise by `3.4×`, and stacking a Fusion background `Gain` on top of a shadow/midtone curve lift multiplies noise geometrically. On un-denoised high-ISO footage, keep worst-channel noise gain (`wb × slope × upstream_gain`) at or below `~2.0×` in the shadow/mid band, and inspect **chroma U/V** and the static background cells of `frame-noise` — never the luma median alone. A curve that maps 10/255 to 22/255 has a slope above 2 there and doubles the grain in everything that dark — which in an interior is most of the frame. It will measure like a good grade and look like a bad one.

Check it directly: take a flat dark patch, and compare the standard deviation of
its sample-to-sample differences before and after. On one dark-church session,
the first curve took background noise from sigma 0.87 to 1.88 while it took the
subject from 70 to 163. The fix was to hold the bottom of the curve **below** a
slope of 1 and put all the lift in the band the subject occupies — background
ended up darker than the source, noise back to 1.04, subject still at 154.

So: shape the curve so the levels that carry only noise stay flat or fall, and
the levels that carry the subject get the slope.

**Done that way, a curve beats a gain on both counts at once.** Measured on the same
shot: a flat 1.6x gain put lit skin at 44% and grain at 1.59x the source. A curve
holding the shadows at slope 0.8-1.1 and spending 2.4 in the mids put skin at 65%
*and* grain at 1.33x — brighter subject, cleaner picture, because most of a dark
interior is background and the background is where the flat gain was wasting its
slope. The grid shows the trade honestly: background cells fell from 2.0 to 1.6,
subject cells rose. Prefer the version that spends slope where the subject is.

## What a curve cannot do

**A global curve cannot separate two things that share a luminance.** Black
clothing in a dark room sits at the same level as the wall behind it, so any
curve that brings out the jacket brings out the wall's grain in exactly the same
proportion. There is no control-point arrangement that escapes this.

When that is the limit, the answer is not a better curve:

- **Noise reduction first, then lift.** This is the real unlock for a high-ISO
  interior, and it should come BEFORE the curve is finalised, not after — a grade
  designed around ugly grain is a grade held back by it.
- **A qualifier or mask** to lift the subject without the background.

Say which limit you have hit rather than iterating a curve that cannot get there.

### Noise reduction, and how much

Work out the requirement rather than guessing at a slider. If the graded grain
measures `sigma_g` and the source measures `sigma_0`, the grade has amplified it
by `sigma_g / sigma_0`, and NR has to remove `20*log10(sigma_g/sigma_0)` dB just
to get back to where the footage started — plus whatever the footage's own grain
already costs.

Two sources of grain, and only one of them is the grade's fault:

- **What the curve added.** Bounded by the slope, and fixable by reshaping.
- **What the footage arrived with.** 8-bit 4:2:0 log at high ISO is grainy in the
  shadows no matter what; a grade that makes the picture viewable only reveals it.
  No curve helps here.

Check which you have before reaching for NR. A 1.3x amplification is the curve;
a picture that is still noisy at 1.0x is the sensor.

### Settings, and why "raise it until the grain goes" is the wrong instruction

That instruction was in this file and it is what produced a background that
"looks weird". Threshold above the noise does not remove grain, it removes
low-contrast *detail* — and out-of-focus architecture is nothing but
low-contrast detail, so it turns to a shifting plate while the grain it was aimed
at was never worth the trade.

**Set the threshold from the measurement instead.** Read `frame-noise`, and start
at roughly the measured percentage, not above it:

| measured luma | Temporal NR luma | chroma | spatial |
|---|---|---|---|
| under 0.5% | none | none | none |
| ~1% | 3-5 | 5-8 | none |
| ~2% | 6-10 | 10-15 | only if pattern noise remains |
| over 3% | 12-18 | 18-25 | yes |

Frames 2, Motion Est. Type Better, Motion Range **Small** for a locked-off shot —
the range is how far it hunts for a match, and on a tripod there is nothing to
hunt for, so a wider range only finds false matches in the background. Blend 0
until it is otherwise right; Blend is a retreat, not a tuning control.

Then converge by measurement, not by staring: render a few seconds, re-run
`frame-noise`, and stop when the number is under about 0.5%. Going further buys
nothing visible and costs texture.

Chroma can run above luma at the same measured level because chroma NR is nearly
free to the eye — but it is not free, and if chroma already measures under 0.5%
there is nothing there to remove.

**In Resolve** (Studio only), Color-page Motion Effects NR is not exposed in the
Color scripting API, **but the same GPU Temporal/Spatial NR IS scriptable in
Fusion** via `comp.AddTool("ofx.com.blackmagicdesign.resolvefx.NoiseReduction")`
— which also puts NR *before* the Color-page grade automatically. Key inputs:
`neighbourhoodWidth="NeighbourhoodWidth2"`, `moEstType="MoEstModeTVL1"` (Better),
`motionRange="MotionRangeSmall"`, `temporalThreshIsSplit=1.0`,
`temporalLumaThresh`, `temporalChromaThresh`, `temporalBlend=0.0`,
`spatialLumaThresh=0.0`, `spatialChromaThresh=0.0`.

## Matching shots from different cameras

The anchors are materials -- one pale low-saturation surface (lit stone, a
painted case), the black clothing, and skin -- measured on the DELIVERED
render, with skin matched on hue rather than level when the subjects sit in
different light. Two findings from a three-camera church shoot (the worked
chain is `migrations/2024-05-21-laurens-leuven/grade-luts.py` in arc) govern
how far to trust those numbers:

- **Matching the meter is not matching the perception.** With the case matched
  to within two code values in all three angles, the picture still read as
  three different rooms: each frame's surround differs (one shot is mostly
  black coat, another is wall-to-wall lit case), the eye adapts to the
  surround, and identical patch values read as different colours. The finished
  match carried a deliberate 10-level spread on the very anchor that had been
  "matched", set by eye. Converge the meter into a family, then finish at
  thumbnail size.
- **Judge every round on a side-by-side strip of all angles at thumbnail
  size.** Faults invisible at full size are obvious small. And expect a
  percentile-plus-saturation patch mask to re-select different pixels on every
  regraded render -- it is a moving measurement, so trends across rounds are
  only trustworthy from fixed-coordinate patches (a hand-picked skin box) or
  from the eye.

**Translate colour feedback into axes before touching anything.** Each row is
a real note from that shoot and the fix that measured right:

| the note | the axis, and the fix |
|---|---|
| "yellow, no reds" in skin | blue starvation. Hue angle 60(G-B)/(R-B): red-orange skin sits near 11 deg, yellow at 18+. Desaturation can NEVER fix a yellow cast -- it cannot add blue -- so raise B toward the reference B/R, capped |
| "no blues in it at all" | count lit pixels with B > R against a neutral angle AND the ungraded source. The source usually has the blue (8-10% there against 2.7% delivered) and the grade's warm slope killed it; give it back only to pixels already relatively cool, so the approved warm subjects hold |
| "a bit green" | G against BOTH neighbours. A warm correction that moves only R and B leaves the green exactly where it was; trim G itself |
| "dismal, too dark" right after a desaturation | luma is unchanged -- the colourfulness was propping up apparent brightness (Helmholtz-Kohlrausch). The fix is a midtone lift, not more colour |

**Two stages that each fixed a defect can stack into a new one.** A warm-pixel
desaturation tuned when it ran alone, plus a lift whose top compression also
flattens hue, left skin LESS saturated than the reference it was matched to.
When a stage is added downstream, re-sweep the ones upstream.

## When one primary cannot hold the shot: bake the grade as a 3D LUT

A shot with two illuminants -- a face lit by a warm lamp against a wall lit by
the window -- or a material-selective cast cannot be fixed by any
slope/offset/power: the correction that fixes one material un-fixes the other.
An RGB-to-RGB 3D LUT can express per-material corrections and stays
scriptable, diffable and reproducible: bake the whole chain (base grade plus
secondaries) offline and apply one .cube per camera.

- **A secondary in a LUT is a membership function times a capped gain.** Pick
  the axis that actually separates the materials: chroma when it can (warmth
  1 - B/R separates skin at 0.67 from near-neutral stone at 0.09), luma when
  chroma cannot (bright pipe metal and cream stone both sat at B/R 0.84, but
  the stone topped out near luma 160 and the metal's speculars ran 180+), or a
  band with a cut (blue restored over B/R 0.80..0.95 with a cut above 1.00 so
  blue glass kept its blue). Smoothstep the membership and cap the gain -- an
  uncapped pull to a fixed chroma target turned wood pink; a 1.25x cap kept it
  brown while the same rule fixed skin.
- **Tune every secondary against two materials at once**: the one being fixed
  AND the nearest one that must not move, both through the full chain.
- **Grid error is measured, not assumed.** Evaluate the baked grid against the
  exact transform on real frame pixels; at 65 points expect a mean near 0.1
  and a max of 2-3 8-bit levels, worst where a luma-gated stage is steep.
- **Preview cheaply.** A stage appended at the END of the chain previews
  directly on the delivered render's own pixels; a mid-chain change needs the
  full chain simulated on ungraded source frames -- and the simulation is
  trusted only after it reproduces the delivered numbers at the current
  settings.
- After any re-bake: re-render, re-measure on the delivered file, and re-run
  the noise and empty-code checks whenever a stage adds slope.

## Correcting a whole angle without touching the grades already on it

When the clip grades are approved and only one thing is wrong across the angle,
the correction goes AFTER them, once, in a **colour group's post-clip graph**:

    cg = project.AddColorGroup("voice")        # on the PROJECT, not the timeline
    for it in items: it.AssignToColorGroup(cg)
    cg.GetPostClipNodeGraph().SetLUT(1, "session/angle.cube")

Nothing existing is disturbed and deleting the group undoes the lot, which is what
makes it the right first move on "the colour is ugly" when the picture has been
approved. The alternatives are worse: there is no `AddNode` in the scripting API,
so per-clip means overwriting a node that is already doing something, and a node
carrying a power window would confine the correction to that window.

`AddColorGroup` and `GetColorGroupsList` are on the **Project** even though the
README describes the list as "all group objects in the timeline"; calling them on a
Timeline returns None and fails as a TypeError.

## Propagating one clip's grade to the whole project

    bin/resolve-copy-grade --from "Fauré T14" --export-lut "session grade.cube" --save

**`TimelineItem.CopyGrades([targets])` does not work across timelines.** It
returns `True`, reports success on every target, and changes nothing whatsoever —
measured on 21.0.4 against seventeen targets that all still held their old LUT
node afterwards. Nothing in the README says so. If a project is one timeline per
take, which is the normal shape here, this is the call that looks right and is
useless.

What works is the gallery: grab a still from the graded clip, `ExportStills(...,
"drx")`, then `Graph.ApplyGradeFromDRX(path, 0)` on each target. That replaces
whatever the target carried on that layer, LUT node included.

Three API details that each cost a run: `GrabStill()` is on the **Timeline** and
needs the Color page up and the playhead on the clip; `ApplyGradeFromDRX` is on
the **Graph**, not the TimelineItem; `SaveProject()` is on the **ProjectManager**,
not the Project. `ExportCurrentFrameAsStill()` is on the Project.

**Verify by measurement, not by return value.** Read each target's node graph back
(`GetToolsInNode`), and prove the look on a couple of them: export a still with
the node enabled and again with `SetNodeEnabled(1, False)`, and compare the two —
the ratio between them is the grade, and it should match the source clip's.

**Make the grade survive a rebuild.** It lives only in the Resolve database, so a
project rebuilt from its spec comes up ungraded. Two ways out, and prefer the first
when it applies:

- **If the grade is a per-channel gain** — a white balance, an exposure trim, or
  both — it is three numbers per group of clips. Write them in the session notes
  and re-apply with `bin/resolve-set-grade --slope "R G B"`. Text, diffable, and it
  says what it means; a 33³ cube of the same thing does not.
- **Otherwise export a cube:**
  `TimelineItem.ExportLUT(resolve.EXPORT_LUT_33PTCUBE, path)`. Pass the
  `resolve.EXPORT_LUT_*` constants, not the integers they happen to equal.

**`SetCDL()` replaces the node's primary correction — it does not stack on it.**
Write 0.9 over a hand-made 1.6 and the clip ends up at 0.9, not 1.44, so the slope
you write must be the total you want (multiply the trim into the gain yourself).
There is no `GetCDL` and no `AddNode` in the API, so it cannot be read back and a
second node is not available: the only proof is a still with the node enabled
against one with it disabled.

## Applying a LUT across a project in Resolve

`TimelineItem.SetLUT(nodeIndex, lutName)` where the name is relative to the LUT
library. Two things make this fail silently:

- **`SetLUT` refuses an absolute path outright.** The cube must sit in the
  LUT library and be named relative to it (`leuven/leuven-close.cube`).
- **`Project.RefreshLUTList()` must be called after copying a new `.cube` into
  the library.** Until then Resolve has not scanned it and `SetLUT` just returns
  `False` with no error. This costs an afternoon if you do not know it.
- Re-applying the same LUT **name** after changing the file's contents is how you
  force Resolve to reload it; it caches by name.

Verify with `GetLUT(1)` per clip rather than trusting the return value in bulk.

Keep the `.cube` with the project as well as in the library, so the grade travels
with the session, and name it for the session rather than one piece in it.
