# Two presets for the ZV-E10 II: broadcast 4K concert, Europe and US

For the shoot itself, open `camera-card.html` beside this file — same settings,
no reasoning. For the 3×5 bag card, print `focus-card.pdf`. This page is the why.

Every menu path and interaction below is verified against the ZV-E10M2 Help Guide
(`Sony ZV E-10 II Manual.pdf`, 549 pp.).

## Step 0: the switch, every single time

The **Still / Movie / S&Q switch** is a physical control. If it is on S&Q you get
2× slow motion and **no audio at all** (manual pp. 271, 340), and neither
`Camera Set. Memory` nor `Save/Load Settings` can override it. That is what caused
silent 2× clips on 2026-04-07 and an "Audio Off" warning on Cam 2 on 2026-12-19.

**Movie. Look at it. Then start.**

## Step 1: region, before you recall anything

    MENU -> Setup -> Area/Date -> NTSC/PAL Selector   (p. 475)

- **Europe / UK -> PAL** (25p / 50p)
- **US -> NTSC** (24p / 30p / 60p)

**24p is NTSC-only** on this body (pp. 269–270). Region is **not** stored in
`Camera Set. Memory`, so it is always the first move. Offload the card first in
case the body asks to format.

## Step 2: the two presets

| | Europe / UK | US |
|---|---|---|
| NTSC/PAL Selector | PAL | NTSC |
| File Format | **XAVC S 4K** *(or XAVC S-I 4K on V90)* | **XAVC S 4K** *(or XAVC HS / S-I 4K)* |
| Record Setting | **25p 140M 4:2:2 10-bit** *(250M S-I)* | **24p 100M 4:2:2 10-bit** *(240M S-I)* |
| Shutter speed | **1/50** (180°) | **1/60** (144°) |
| …if PWM LED stage lights band | **Var. Shutter** auto-scan (p. 295) | **Var. Shutter** auto-scan (p. 295) |
| Exposure mode | Manual (M) | Manual (M) |
| ISO | **800**, or **2500** in low light | **800**, or **2500** in low light |
| Log Shooting Setting | **On (Flexible ISO)** · `S-Gamut3.Cine` | **On (Flexible ISO)** · `S-Gamut3.Cine` |
| LUT / Monitoring | `Select LUT: s709` · `Display LUT: On` | `Select LUT: s709` · `Display LUT: On` |
| White balance | Manual Kelvin | Manual Kelvin |
| SteadyShot | **Off** (tripod, p. 321) | **Off** (tripod, p. 321) |
| Breathing Comp. | **Off** in locked MF (p. 324) | **Off** in locked MF (p. 324) |
| Focus Mode | Manual Focus, AF on held **C1** | Manual Focus, AF on held **C1** |

### Codecs (pp. 81, 266–270, 279, 463)

- **Stay in 24p / 25p, never 50p / 60p for concerts:** 24p/25p reads the full
  APS-C sensor (5.6K oversampled, no crop) and runs far cooler. 50p/60p adds a
  **1.1× sensor crop** (p. 279) and hits thermal shutdown in ~30–60 min (p. 463).
- **`XAVC S 4K` (H.264 Long-GOP, U3/V30+ card):** 25p **140M** (~60 GB/hr; a
  256 GB card holds ~4 hours continuously) / 24p **100M** (~45 GB/hr), 4:2:2
  10-bit. Decodes at 35 fps in software on M4 Max (measured 2026-08-10).
- **`XAVC HS 4K` (HEVC Long-GOP):** offers **24p 100M 4:2:2 10-bit** in NTSC
  only — **no 25p or 30p** (p. 268).
- **`XAVC S-I 4K` (H.264 All-Intra, requires SDXC V90):** 25p **250M** / 24p
  **240M** 4:2:2 10-bit (~110 GB/hr). Zero inter-frame compression and effortless
  Resolve scrubbing when you have V90 cards and storage headroom.

### Shutter & LED banding (pp. 295, 542)

Mains light flickers at twice mains frequency:
- **Europe (50 Hz → 100 Hz flicker, 10 ms period):** 25p at **1/50** (20 ms) is
  both exact 180° and exactly 2 flicker periods.
- **US (60 Hz → 120 Hz flicker, 8.33 ms period):** 24p at **1/60** (16.67 ms,
  144°) is 2 exact periods. Standard movie shutter steps in 1/3 EV (`1/40`,
  `1/50`, `1/60`, p. 542) — there is no normal `1/48` stop.
- **PWM LED stage lights (any country):** modern hall LEDs often band even at
  1/50 or 1/60. Fix with `Shooting -> Shutter/Silent -> Anti-flicker Set. ->
  Var. Shutter: On -> Var. Shutter Set.` and press **Center** to auto-scan the
  decimal shutter speed that eliminates the stripes (p. 295).

## Step 3: S-Log3, exposure, and why not Picture Profile

Sony removed PP7/PP8/PP9 from the ZV-E10 II's default Picture Profiles (p. 230
only ships PP1–6, PP10 HLG2, PP11 S-Cinetone, and PPLUT1–4). Use the native Log
pipeline instead:

    MENU -> Shooting -> Image Quality/Rec -> Log Shooting Setting   (p. 223)
        Log Shooting:   On (Flexible ISO)
        Color Gamut:    S-Gamut3.Cine
        Embed LUT File: On          (requires SDXC card; metadata only, not baked)
    MENU -> Exposure/Color -> Color/Tone -> Select LUT -> s709      (p. 224)
    MENU -> Setup -> Display Option -> Display LUT -> On            (p. 226)

- When `Log Shooting` is `On (Flexible ISO)`, `Picture Profile` (p. 234),
  `Creative Look` (p. 229), `D-Range Optimizer` (p. 199), and `Gamma Display
  Assist` (p. 337) are locked `Off` automatically — no accidental sharpening.
- **`No LUT` / `LUT OFF` on screen (p. 530):** `Display LUT` is **LCD preview
  only** and never touches the recorded S-Log3 file. If the screen looks drab and
  says `No LUT`, check that `Display LUT` is `On` *and* `Select LUT` is `s709`
  (not `S-Log3`).
- **Dual base ISO is 800 and 2500:** 2500 is cleaner than 1600–2000; past 2500
  shadow grain climbs fast.
- **Zebras vs. Display LUT:** With `Display LUT: On`, zebras read the **LUT
  output** (put lit skin around 60–70%, watch `100+` clip). Assign `Display LUT
  Switch` to Fn (p. 226) if you want to check raw S-Log3 IRE (41% mid-gray,
  52% skin, `94+` clip).
- **Manual white balance in Kelvin, not AWB:** Warm concert halls typically sit
  around 2800–3400 K. Locked Kelvin lets one Resolve grade cover the whole set.

## Step 3b: focus, for a shot you are not standing behind

Movie mode only offers **Continuous AF** and **Manual Focus** — no AF-S, no DMF,
and no `Tracking` Focus Area (pp. 133, 135). Resting in **Manual Focus** is the
only state where nothing can pull focus mid-piece.

**Why C1 is required (half-shutter does not work):** in `Manual Focus` movie
mode, half-pressing the shutter button never autofocuses (and `REC w/ Shutter: On`
disables half-press AF anyway, p. 382). `AF On` on a custom key is Sony's
explicit movie-mode override:

> When shooting a movie, you can perform auto-focusing by holding down the custom
> key to which [AF On] is assigned even in the manual focusing mode. — p. 176

Configure with the physical switch on **MOVIE** (custom keys are stored per mode,
p. 363):

    Focus -> AF/MF -> Focus Mode -> Manual Focus                           (p. 132)
    Focus -> AF/MF -> AF w/ Shutter -> Off · Pre-AF -> Off                 (pp. 175, 178)
    Focus -> AF/MF -> AF Transition Speed -> 7 (Fast)                      (p. 171)
    Focus -> Focus Area -> Focus Area -> Spot: M                           (p. 134)
    Focus -> Subject Recognition -> Subject Recog in AF -> On (Human)      (p. 144)
    Focus -> Focus Assistant -> Initial Focus Mag. (movie) -> x4.0         (p. 190)
    Focus -> Focus Assistant -> Focus Magnif. Time -> No Limit             (p. 189)
    Focus -> Peaking Display -> On · Level: Low · Color: Red               (p. 193)
    Setup -> Operation Customize -> Custom Key/Dial Set. (Movie):          (p. 363)
        C1 (Defocus)  -> AF On              (disarms Background Defocus)
        Center Button -> Focus Magnifier
        Trash (Del)   -> Focus Map          (disarms Product Showcase!)
    Setup -> Touch Operation -> Shooting Screen -> Shooting Screen -> Off  (p. 282)

- **Focus Map (p. 192):** Warm dots = in front of focus, cool dots = behind,
  **clear (no dots) = sharp**. Uses real phase-detect depth data — ideal when
  people are in the way or checking that both singer and pianist sit inside the
  in-focus slab.
- **Touch Focus alternative (p. 286):** If you prefer tapping the screen, setting
  `Touch Func. in Shooting: Touch Focus` temporarily runs AF in MF mode and
  **automatically returns to MF once locked** — but leaving touch screen `Off`
  avoids accidental bumps during setup.
- **Clean LCD without text clutter:** Press **`DISP`** (top of control wheel,
  p. 67) once to toggle to **`No Disp. Info.`**.
- **Never zoom after focusing on non-parfocal zooms.** Power zooms (such as the
  kit `SELP16502`) also retract on power cycle and do not support `AF Assist` /
  `Preset Focus/Zoom` in Movie mode (pp. 173, 182). Mechanical zooms (like the
  Tamron 28–75 mm f/2.8) hold zoom position across power cycles, but still
  re-check focus after any framing move.
- **A lens's own AF/MF switch stays on AF** — MF on the lens disables `AF On`
  (p. 174).

### Tuned AF-C (only for a shallow-DoF close-up where performer leaves the plane)

If a tight angle at f/1.8–f/2.8 genuinely needs continuous AF, store it in
**`Camera Set. Memory` slot 3** (never default AF-C):
`Focus Mode: Continuous AF`, `Focus Area: Spot: L` or `Zone`,
`Face Memory + Regist. Face Priority: On` (pp. 153–154),
`AF Subj. Shift Sensitivity: 1 (Locked on)` (p. 172),
`AF Transition Speed: 2` (p. 171), `Breathing Comp.: On` (p. 324).

## Step 3c: concert reliability, silence, power & remote monitoring

- **Tripod stabilization OFF:** `Shooting -> Image Stabilization -> SteadyShot ->
  Off` (p. 321). Leaving `Active` on a tripod causes micro-jitter, adds a
  **1.4× crop** (p. 279), and caps ISO at 6400 (p. 541).
- **Vlog traps OFF:** `Product Showcase Set: Off` (p. 125), `Cinematic Vlog Set.:
  Off` (p. 128), `Soft Skin Effect: Off` (p. 235). Remapping `C1` and `Trash`
  physically disarms the two bumpable vlog buttons (pp. 37, 39).
- **Concert-hall silence:** `Setup -> Sound Option -> Audio Signal(Shooting):
  Off` and `Audio Signal(Start/End): Off` (pp. 476–477).
- **Visibility & lockout:** `Shooting -> Shooting Display -> Emphasized REC
  Display: On` (red border, p. 334), `Setup -> Setup Option -> REC Lamp: On`
  (p. 479, `Off` if reflecting in glass), `Setup -> Operation Customize -> REC w/
  Shutter: On` (p. 382), `Different Set for Still/Mv`: check all 8 items (p. 378),
  `Dial / Wheel Lock: Lock` (hold `Fn` to lock dials; `MENU + Fn` 5 s locks all
  buttons except shutter, p. 381).
- **Clean scratch audio for sync (pp. 340–344):** `Audio Recording: On`,
  `Microphone Directivity: Front` (not `Auto`), `Wind Noise Reduct.: Off`,
  `Audio Rec Level: ~12–16` so loud peaks don't crush the limiter.
- **Thermal survival (fanless body, 60–180 min concerts):**
  `Setup -> Power Setting Option -> Auto Power OFF Temp. -> High` (p. 463), flip
  the LCD **out away from the body**, shoot 24p/25p, and enable `Airplane Mode`
  if not monitoring over Wi-Fi.
- **3-hour power with built-in UPS (no dummy batteries, no loose spares):**
  `Setup -> USB -> USB Power Supply -> On` (p. 467). Clamp a compact USB-C PD
  power bank (**9V/3A = 27W+ minimum**; 10,000 mAh ≈ 4.5+ hr, 20,000 mAh ≈ 8+ hr)
  to each tripod leg into the camera's USB-C port. The internal NP-FZ100 stays
  inside at 100% as an automatic failover UPS (Sony powers from USB-C without
  charging the internal battery while rolling, avoiding charging heat). Night
  before: leave batteries inside cameras and charge 2 cameras + 2 power banks on
  one 4-port 100W USB-C GaN charger.
- **iPad multi-cam monitoring (`Monitor & Control` app):** Sony's free
  **Monitor & Control** app supports the **ZV-E10 II on firmware Ver. 1.02+**
  (up to 4 cameras simultaneously on an iPad over Personal Hotspot or a 5 GHz
  pocket travel router — real-time LUT preview, waveform, false color, touch
  focus, synced REC). Update via SD card (`BODYDATA.DAT` in root → `Setup ->
  Setup Option -> Version -> Body -> Software Update`, ~6 min per body, battery
  ≥51%). *Stress-test 3 hr at home with Wi-Fi ON before trusting a fanless body
  for a full warm-hall concert.*

## Step 4: global settings vs. `Camera Set. Memory` & cloning Cam 1 → Cam 2

`Camera Set. Memory` (in-camera slots `1–3`, **not** card `M1–M4` which format
erases, p. 367) saves **shooting parameters** (exposure, codec, Log, focus mode,
SteadyShot) — it does **not** save Custom Keys, Touch Operation, Peaking, Audio
Signals, or `Auto Power OFF Temp.` (p. 362).

    Shooting -> Shooting Mode -> Camera Set. Memory -> 1   (Europe PAL)
    Shooting -> Shooting Mode -> Camera Set. Memory -> 2   (US NTSC)

**Clone 100% of Cam 1 to Cam 2 in 10 seconds** (including Custom Keys, Log,
temp, audio, and `Cam.Set 1/2` — everything except Date/Time, Wi-Fi, Face Memory,
and custom WB slots, pp. 488–489):

    Cam 1: Setup -> Reset/Save Settings -> Save/Load Settings -> Save
    Move SD card to Cam 2 (switch on MOVIE, same PAL/NTSC)
    Cam 2: Setup -> Reset/Save Settings -> Save/Load Settings -> Load

Keep a copy of the saved settings file off the card (formatting erases it). Note
that `Save/Load Settings` is unavailable while currently in `Cam.Set` recall mode
(p. 489) — exit `Cam.Set` to normal `M` mode before saving.

## Step 5: prove it, from the clip

    sony-clip-info --deep --expect profiles/sony-4k-cinematic-pal.yml CLIP.MP4
    sony-clip-info --deep --expect profiles/sony-4k-cinematic-ntsc.yml CLIP.MP4
    camera-card-check --install-agent --expect profiles/sony-4k-cinematic-pal.yml

Both profiles assert resolution, 10-bit 4:2:2, real-time (not S&Q), audio
present, frame rate, shutter angle, ISO ceiling (`<=2500`), S-Log3, and
`focus: locked`.

## Related hardware research

Local purchase research for upgrading bodies, lenses, 3-hour USB-C PD power,
and iPad multi-cam monitoring lives in `~/Projects/absurdlyoptimized/shopping/research/`:

- `concert-2cam-3hr-rig-synthesis.html` — 2-camera 3-hour system synthesis (iPad
  `Monitor & Control` vs. Canon/Panasonic/Blackmagic, USB-C PD UPS power banks,
  FX3/FX30 fan `Off in Rec` near classical mics, and the ZV-E10 II v1.02 test).
- `concert-emount-lightweight-lens-comparison.html` — zoom-only low-light
  E-mount lens comparison (Sony 28–70 mm f/2 GM, Tamron 35–150 mm f/2–2.8, and
  Tamron 28–75 mm f/2.8 + FX3).
- `final/cinema-camera-comparison.html` — full-frame cinema body comparison
  (FX3, Canon C50, Panasonic S5 IIX).
