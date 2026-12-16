// product-video -- put a product's frames into a film.
//
//     product-video storyboard.json --frames DIR --out film.mp4 [--audio a.wav]
//                   [--backdrop DIR] [--gain-db X] [--width 1920] [--poster-at 4] [--loop]
//     product-video storyboard.json --check          the storyboard alone
//     product-video storyboard.json --layout [--variant NAME]   where the device goes
//
// `--variant NAME` cuts the storyboard's named block (`vertical`, or the
// built-in `phone`: the phone alone on black, no words, no camera), for the
// layout and the film alike.
//
// The division of labour, which is the whole reason this exists:
//
//   a FRAME SOURCE, one per product, drives the product through a scripted
//   timeline and writes bare frames -- `%05d.png` of the product and nothing
//   else -- plus `timeline.json` saying what shape it drew, what its window is
//   called, and where each camera move was aiming, since where `autoedit` is on
//   screen is something only the product knows.
//
//   this TOOL, shared, does everything that is film rather than product: the
//   window around it, the camera, the cards and titles and keycaps, the mux, the
//   loudness, the poster. So arc, an iPhone app and a web page come out looking
//   like three films from one house.
//
// The grammar is skills/product-video/reference/storyboard.md. The reference
// frame source is `Arc --movie` in ~/Projects/arc.

import AppKit

let arguments = CommandLine.arguments
func text(_ name: String) -> String? {
    guard let at = arguments.firstIndex(of: name), at + 1 < arguments.count else { return nil }
    return arguments[at + 1]
}
func number(_ name: String, _ fallback: Double) -> Double {
    Double(text(name) ?? "") ?? fallback
}

guard arguments.count > 1, !arguments[1].hasPrefix("-") else {
    fail("usage: product-video storyboard.json --frames DIR --out film.mp4 [--audio a.wav]")
}
/// The shape this run cuts: the storyboard's own, or the variant named.
let variant = text("--variant") ?? (arguments.contains("--vertical") ? "vertical" : nil)
let storyboard = Storyboard(path: arguments[1], bezel: text("--bezel"), variant: variant)
storyboard.checkBeat()
storyboard.checkWords()
let shape = storyboard.geometry(variant: variant)

if arguments.contains("--check") {
    print("the storyboard reads, and every title lands on the beat")
    exit(0)
}

/// Where the product's own picture sits inside the film's frame, and what goes
/// around it. One rule, in the half of the pipeline that owns the look -- and
/// `--layout` prints it, because the frame source needs the same rectangle to
/// know what the device is standing in front of, and two implementations of
/// "centred at 88% of the height" would drift on the first change.
func layout(canvas: CGSize?, product: CGSize, chrome: String?)
    -> (canvas: NSRect, product: NSRect, device: (Film.Device, NSRect)?) {
    guard let canvas else {
        // No canvas: the product IS the picture, with a strip of window on top.
        let bar = chrome == "macos" ? Film.barHeight : 0
        return (NSRect(x: 0, y: 0, width: product.width, height: product.height + bar),
                NSRect(x: 0, y: 0, width: product.width, height: product.height), nil)
    }
    let frame = NSRect(origin: .zero, size: canvas)
    guard let chrome, chrome != "macos" else {
        let bar = chrome == "macos" ? Film.barHeight : 0
        let box = NSRect(x: frame.midX - product.width / 2,
                         y: frame.midY - (product.height + bar) / 2,
                         width: product.width, height: product.height)
        return (frame, box, nil)
    }
    let device = Film.device(chrome, for: product)
    let stood = Film.stand(device, in: frame, fill: shape.deviceFill, top: shape.deviceTop)
    return (frame, stood.screen, (device, stood.bezel))
}

if arguments.contains("--layout") {
    let places = layout(canvas: shape.canvas, product: shape.size, chrome: shape.chrome)
    // In master pixels, which is what an ffmpeg crop wants.
    func pixels(_ box: NSRect) -> [String: Int] {
        ["x": Int((box.minX * shape.scale).rounded()),
         // Top-left origin, because every other tool in a pipeline counts down.
         "y": Int(((places.canvas.height - box.maxY) * shape.scale).rounded()),
         "width": Int((box.width * shape.scale).rounded()),
         "height": Int((box.height * shape.scale).rounded())]
    }
    let said: [String: Any] = [
        "scale": shape.scale,
        "canvas": ["width": Int((places.canvas.width * shape.scale).rounded()),
                   "height": Int((places.canvas.height * shape.scale).rounded())],
        "screen": pixels(places.product),
        "camera": shape.camera,
        "chrome": shape.chrome ?? NSNull(),
    ]
    let data = try! JSONSerialization.data(withJSONObject: said, options: [.sortedKeys])
    print(String(data: data, encoding: .utf8)!)
    exit(0)
}

guard let frames = text("--frames"), let out = text("--out") else {
    fail("--frames DIR and --out FILM.mp4 are both needed")
}
let timeline = Timeline(path: "\(frames)/timeline.json")
let titles = shape.words ? storyboard.titles() : Storyboard.Titles()
let moves = shape.camera ? timeline.camera : []
let places = layout(canvas: timeline.canvas,
                    product: CGSize(width: timeline.width, height: timeline.height),
                    chrome: timeline.chrome)
let canvas = places.canvas
let backdrop = text("--backdrop")
// Where the words must not land. A product that fills the picture leaves this
// nothing and the titles go over the middle as they always have; one standing in
// a room is usually a screen full of words, and a title on top of them is two
// sentences in one place.
if places.device != nil {
    Film.keepClear = places.product
} else if let band = timeline.titleBand {
    // The product fills the picture; keep the words to a band at its top.
    let top = places.product.height * band
    Film.keepClear = NSRect(x: places.product.minX, y: places.product.minY,
                            width: places.product.width, height: places.product.height - top)
} else {
    Film.keepClear = nil
}

Film.caption = shape.wordsAt.map { ($0, shape.wordsSize) }

// MARK: the frames

let dressed = "\(frames)/dressed"
try? FileManager.default.createDirectory(atPath: dressed, withIntermediateDirectories: true)

/// How far into a camera move we are, and how far it is going.
func camera(at time: Double) -> (scale: CGFloat, target: CGFloat, focus: CGPoint)? {
    var state: (scale: CGFloat, target: CGFloat, focus: CGPoint)?
    for move in moves where move.at <= time {
        let done = min(1, max(0, (time - move.at) / max(move.seconds, 0.001)))
        // Cubic ease in and out, and the SAME eased fraction drives all three axes -- the two
        // the camera pans across and the one it dollies along. A real camera is one object on
        // one arm: it cannot start its sideways move on a different curve from its move
        // forward. Easing each axis separately, or easing only the dolly as this did, gives a
        // move that arrives in stages and reads as a computer doing it. Cubic rather than the
        // quadratic it used to be because the gentler ends are the whole difference between a
        // camera being pushed and a value being animated.
        let eased = done < 0.5 ? 4 * done * done * done : 1 - pow(-2 * done + 2, 3) / 2
        let from = state?.scale ?? 1
        // The focus travels WITH the scale, on that same curve. It used to be taken whole on
        // the move's first frame while only the scale interpolated, so a pull-back aimed
        // anywhere but where the push-in ended jumped sideways in one frame and then zoomed --
        // which reads as a cut to a second camera rather than as one camera moving.
        let fromFocus = state?.focus ?? move.focus
        let focus = CGPoint(x: fromFocus.x + (move.focus.x - fromFocus.x) * eased,
                            y: fromFocus.y + (move.focus.y - fromFocus.y) * eased)
        state = (from * pow(move.to / from, eased), move.to, focus)
    }
    return state
}

/// How much of the camera's move the room behind the product takes.
///
/// Everything used to travel under one transform, which is a photograph being magnified: the
/// wall behind the phone grew exactly as fast as the phone did, and the shot read as flat. A
/// real lens moving closer sees the near thing change much faster than the far one. Well under
/// half is enough -- parallax is read from the RATE things separate, and a room that moves
/// visibly at all stops the picture being a poster.
let roomParallax: CGFloat = 0.4

/// Whether the next words begin where these ones end, near enough that fading
/// the first out would put a hole between two halves of one thought.
func handsOver(at end: Double) -> Bool {
    let starts = titles.cards.map { $0.start } + titles.steps.map { $0.start }
    return starts.contains { $0 > end - 0.05 && $0 < end + 0.05 }
}

for index in 0..<timeline.frames {
    let now = Double(index) / timeline.fps
    let name = String(format: "%05d.png", index)
    guard let source = Film.picture("\(frames)/\(name)") else {
        fail("no frame \(name) in \(frames)")
    }
    // The master's resolution. A product that fills the picture can be measured
    // against its own width; one standing in a room cannot, because the picture
    // is bigger than it is, so the frame source says.
    let scale = timeline.scale ?? (source.size.width / timeline.width)
    var room: NSImage?
    if let backdrop {
        guard let picture = Film.picture("\(backdrop)/\(name)") else {
            fail("no \(name) in \(backdrop); the room runs out before the film does")
        }
        guard abs(picture.size.width - canvas.width * scale) < 1.5,
              abs(picture.size.height - canvas.height * scale) < 1.5 else {
            fail(String(format: "the backdrop is %.0fx%.0f but the canvas is %.0fx%.0f -- "
                        + "scale and crop it before it gets here, so what the product is "
                        + "looking at and what is behind it are the same pixels",
                        picture.size.width, picture.size.height,
                        canvas.width * scale, canvas.height * scale))
        }
        room = picture
    }

    guard let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil,
        pixelsWide: Int(canvas.width * scale), pixelsHigh: Int(canvas.height * scale),
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) else {
        fail("could not make a canvas for frame \(index)")
    }
    // Before the context, not after: the context takes its transform from the
    // rep's point size when it is made, so a size set afterwards leaves the
    // drawing at one pixel per point in the corner of a supersampled bitmap.
    rep.size = canvas.size
    guard let context = NSGraphicsContext(bitmapImageRep: rep) else {
        fail("could not make a canvas for frame \(index)")
    }

    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = context

    // The room, the window or bezel, and the product travel together under the
    // camera; the words do not, or they would fly off with the picture and stop
    // being readable. A camera move is aimed in the product's own coordinates,
    // so it comes through the rectangle the product was drawn into -- which for
    // a bare window is the whole picture and for a phone is the glass.
    let box = places.product
    let lens = camera(at: now)
    let focusInCanvas: CGPoint? = lens.map {
        CGPoint(x: box.minX + $0.focus.x * box.width / timeline.width,
                y: box.maxY - $0.focus.y * box.height / timeline.height)
    }
    // The room first, under a WEAKER camera than the product gets, so moving closer separates
    // the two the way a lens does. Drawn and restored on its own so the product's transform is
    // not built on top of it.
    if let colour = shape.background {
        colour.setFill()
        canvas.fill()
    }
    if let room {
        if let lens, let focus = focusInCanvas, lens.scale > 1.0001 {
            let near = 1 + (lens.scale - 1) * roomParallax
            context.saveGraphicsState()
            Film.lens(scale: near, target: near, focus: focus, in: canvas).concat()
            Film.drawBackdrop(room, in: canvas)
            context.restoreGraphicsState()
        } else {
            Film.drawBackdrop(room, in: canvas)
        }
    }
    if let lens, let focus = focusInCanvas, lens.scale > 1.0001 {
        context.saveGraphicsState()
        Film.lens(scale: lens.scale, target: lens.target, focus: focus, in: canvas).concat()
    }
    if let title = timeline.title, timeline.chrome == "macos" {
        Film.drawChrome(title, in: canvas)
    }
    if let (device, bezel) = places.device {
        Film.drawDevice(device, product: source, bezel: bezel, screen: box)
    } else {
        source.draw(in: box)
    }
    if let lens, lens.scale > 1.0001 { context.restoreGraphicsState() }

    for card in titles.cards where now >= card.start && now < card.end {
        Film.drawCard(card.text, then: card.then, start: card.start, end: card.end,
                      now: now, handingOver: handsOver(at: card.end), in: canvas)
    }
    for step in titles.steps where now >= step.start && now < step.end {
        Film.drawStep(step.text, start: step.start, end: step.end, now: now,
                      handingOver: handsOver(at: step.end), in: canvas)
    }
    // A keycap stands for two thirds of a second and goes out over the last
    // fifth, which is about as long as a key feels pressed. It sits where a
    // title sits, and drops below one that is still up rather than landing in
    // the middle of the words.
    if let key = titles.keys.last(where: { now >= $0.at && now < $0.at + 0.7 }),
       !titles.cards.contains(where: { now >= $0.start && now < $0.end }) {
        let underTitle = titles.steps.contains { now >= $0.start && now < $0.end } ? 76.0 : 0.0
        Film.drawKeycap(key.cap, fade: min(1, (0.7 - (now - key.at)) / 0.2),
                        under: underTitle, in: canvas)
    }
    NSGraphicsContext.restoreGraphicsState()

    guard let png = rep.representation(using: .png, properties: [:]),
          (try? png.write(to: URL(fileURLWithPath: "\(dressed)/\(name)"))) != nil else {
        fail("could not write \(dressed)/\(name)")
    }
}

// MARK: the film

@discardableResult
func run(_ tool: String, _ argv: [String]) -> String {
    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    task.arguments = [tool] + argv
    let pipe = Pipe(), errors = Pipe()
    task.standardOutput = pipe
    task.standardError = errors
    try? task.run()
    let output = pipe.fileHandleForReading.readDataToEndOfFile()
    let complaint = errors.fileHandleForReading.readDataToEndOfFile()
    task.waitUntilExit()
    if task.terminationStatus != 0 {
        fail("\(tool) failed:\n" + (String(data: complaint, encoding: .utf8) ?? ""))
    }
    return String(data: output, encoding: .utf8) ?? ""
}

let width = Int(number("--width", 1920))
var encode = ["-y", "-framerate", "\(timeline.fps)", "-i", "\(dressed)/%05d.png"]
if let audio = text("--audio") { encode += ["-i", audio] }
// CRF 17, not 20: at 20 x264 skips the blocks of a dim room panning under a card
// on alternate frames, and the pan visibly stutters (Wavelength's end card: 16
// freezes and 15 jumps in 110 frames at 20, none at 17 or lossless).
encode += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
           "-vf", "scale=\(width):-2"]
if text("--audio") != nil {
    let gain = number("--gain-db", 0)
    if abs(gain) > 0.01 { encode += ["-af", String(format: "volume=%.2fdB", gain)] }
    encode += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
}
encode += ["-movflags", "+faststart", out]
run("ffmpeg", encode)

// No film leaves here jerky: a stall, a catch-up or an uneven cadence fails it, and
// the file goes with it, so nobody posts the one that failed.
let smooth = Process()
smooth.executableURL = URL(fileURLWithPath: "\(ProcessInfo.processInfo.environment["PRODUCT_VIDEO_HOME"] ?? ".")/bin/motion-smoothness")
// The camera's own moves are drawn on a curve and eased to a stop, which the check reads
// as a freeze, so they are not judged; the frame source may name spans of its own eased
// animation (timeline "skip"), judged for stalls alone; it judges everything else.
smooth.arguments = [out] + (arguments.contains("--loop") ? ["--loop"] : [])
    + moves.flatMap { ["--camera", String(format: "%.3f-%.3f", $0.at, $0.at + $0.seconds)] }
    + timeline.skip.flatMap { ["--skip", String(format: "%.3f-%.3f", $0.from, $0.to)] }
try? smooth.run()
smooth.waitUntilExit()
if smooth.terminationStatus != 0 {
    try? FileManager.default.removeItem(atPath: out)
    fail("\(out) is jerky (motion-smoothness, above), so it was not kept", code: jerky)
}

let poster = (out as NSString).deletingPathExtension + "-poster.jpg"
// Inside the film: a poster asked for at the fourth second of a two second film
// is an ffmpeg run that writes nothing and says so in forty lines.
let posterAt = min(number("--poster-at", 3),
                   Double(timeline.frames - 1) / timeline.fps)
run("ffmpeg", ["-y", "-ss", "\(max(posterAt, 0))", "-i", out,
               "-frames:v", "1", "-vf", "scale=out_range=full,format=yuvj420p", "-q:v", "3", poster])

let size = ((try? FileManager.default.attributesOfItem(atPath: out))?[.size] as? Int) ?? 0
print(String(format: "%@ (%.1f MB), %@", out, Double(size) / 1e6,
             (poster as NSString).lastPathComponent))
