#!/usr/bin/env python3
"""The shared compositor: what it puts on a product's frames, and what it refuses.

    python3 tests/test_product_video.py

It is given ten grey frames standing in for a product and a storyboard with a
card, a title, a keystroke and a camera move, and asked whether the film that
comes out has the window, the words and the moves in it. Grey rather than
anything meaningful because none of this knows what a product is -- that is the
whole point of the split, and a test that needed a real app to check a title
would have missed it.

macOS only: the compositor is AppKit, because the look is that text rendering.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TOOL = HERE / "bin" / "product-video"
WIDTH, HEIGHT, FPS, FRAMES = 480, 270, 10, 20

failures = []


def check(label, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}{'' if ok else '  -- ' + detail}")
    if not ok:
        failures.append(f"{label}: {detail}")


def product(tmp):
    """Ten frames of a product that does not exist, plus the timeline a frame
    source owes the compositor."""
    from PIL import Image
    frames = tmp / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for index in range(FRAMES):
        Image.new("RGB", (WIDTH, HEIGHT), (40, 44, 52)).save(frames / f"{index:05d}.png")
    (frames / "timeline.json").write_text(json.dumps({
        "fps": FPS, "frames": FRAMES, "seconds": FRAMES / FPS,
        "width": WIDTH, "height": HEIGHT, "scale": 1,
        "title": "Something - 3 things",
        "camera": [{"at": 1.0, "to": 2.0, "seconds": 0.5, "x": 120, "y": 80}],
    }))
    return frames


def storyboard(tmp, **changes):
    board = {
        "seconds": FRAMES / FPS, "fps": FPS, "beat": 1.0,
        "events": [
            {"at": 0.0, "scene": {"place": "a room"}},
            {"at": 0.0, "card": "One line.", "seconds": 0.6,
             "then": {"text": "And another.", "at": 0.3}},
            {"at": 1.0, "step": "1. A step", "seconds": 0.6},
            {"at": 1.0, "do": "key:up"},
        ],
    }
    board.update(changes)
    path = tmp / "board.json"
    path.write_text(json.dumps(board))
    return path


def run(argv):
    return subprocess.run([str(TOOL)] + argv, capture_output=True, text=True, timeout=300)


def dressing(tmp):
    """The window, the words and the camera, on frames that had none of them."""
    frames = product(tmp)
    board = storyboard(tmp)
    out = tmp / "film.mp4"
    done = run([str(board), "--frames", str(frames), "--out", str(out), "--width", "480"])
    check("a film comes out", done.returncode == 0 and out.exists(),
          done.stderr.strip() or "no file")
    if not out.exists():
        return

    from PIL import Image
    dressed = sorted((frames / "dressed").glob("*.png"))
    check("every frame was dressed", len(dressed) == FRAMES, str(len(dressed)))

    bar = Image.open(dressed[0]).convert("RGB")
    check("the window bar is above the product",
          bar.size == (WIDTH, HEIGHT + 30), str(bar.size))
    # The close button, 14 points in and 15 down from the top of a 30 point bar.
    red = bar.getpixel((20, 15))
    check("and it carries the three lights", red[0] > 180 and red[1] < 120, str(red))

    # A card dims the whole frame; a bare product frame is the grey it was made.
    card = Image.open(dressed[3]).convert("RGB").getpixel((40, 200))
    plain = Image.open(dressed[19]).convert("RGB").getpixel((40, 200))
    check("a card darkens the picture under it",
          sum(card) < sum(plain) - 30, f"{card} against {plain}")

    # The move goes in on the product, so the bar's close button leaves the frame.
    moved = Image.open(dressed[14]).convert("RGB").getpixel((20, 15))
    check("the camera magnifies the picture", not (moved[0] > 180 and moved[1] < 120), str(moved))


def standing_in_a_room(tmp):
    """A product too small to fill the picture: a bezel around it, footage behind
    it, and the two agreeing about where the glass is."""
    from PIL import Image
    room = tmp / "room"
    canvas, scale = (480, 270), 2
    wide, tall = canvas[0] * scale, canvas[1] * scale

    # The product is a flat green, the room a flat magenta. Nothing about either
    # matters except that no pixel of one can be mistaken for the other.
    frames = room / "frames"
    backdrop = room / "backdrop"
    frames.mkdir(parents=True, exist_ok=True)
    backdrop.mkdir(parents=True, exist_ok=True)
    for index in range(FRAMES):
        Image.new("RGB", (220, 478), (0, 200, 0)).save(frames / f"{index:05d}.png")
        Image.new("RGB", (wide, tall), (200, 0, 200)).save(backdrop / f"{index:05d}.png")
    (frames / "timeline.json").write_text(json.dumps({
        "fps": FPS, "frames": FRAMES, "width": 110, "height": 239, "scale": scale,
        "canvas": {"width": canvas[0], "height": canvas[1]},
        "chrome": "iphone-16-pro-max", "camera": [],
    }))

    board = storyboard(tmp, width=110, height=239, scale=scale,
                       chrome="iphone-16-pro-max",
                       canvas={"width": canvas[0], "height": canvas[1]})
    out = room / "film.mp4"
    done = run([str(board), "--frames", str(frames), "--backdrop", str(backdrop),
                "--out", str(out), "--width", str(wide)])
    check("a product in a room becomes a film", done.returncode == 0 and out.exists(),
          done.stderr.strip() or "no file")
    if not out.exists():
        return

    # The compositor is the only thing that decides where the phone stands, and
    # it says so, so the test can look exactly there rather than hunting.
    said = run([str(board), "--layout"])
    places = json.loads(said.stdout)
    glass = places["screen"]
    check("and it says where the glass is",
          places["canvas"] == {"width": wide, "height": tall}
          and 0 < glass["width"] < wide and 0 < glass["height"] < tall,
          said.stdout.strip())

    picture = Image.open(sorted((frames / "dressed").glob("*.png"))[0]).convert("RGB")
    check("the finished frame is the canvas, not the product",
          picture.size == (wide, tall), str(picture.size))

    middle = picture.getpixel((glass["x"] + glass["width"] // 2,
                               glass["y"] + glass["height"] // 2))
    check("the product lands inside the screen hole", middle[1] > 150 and middle[0] < 80,
          str(middle))

    # Beside the phone, at the same height: the room, dimmed but plainly itself.
    outside = picture.getpixel((glass["x"] // 2, tall // 2))
    check("and the room shows outside the bezel",
          outside[0] > 80 and outside[2] > 80 and outside[1] < 80, str(outside))

    # A bezel between the two: titanium is near-neutral, where the product is
    # flat green and the room flat magenta, so a grey pixel can only be the metal.
    # Scanned rather than sampled at one offset, because how thick the rail is
    # depends on how big the phone is in the canvas.
    rail = [picture.getpixel((glass["x"] - step, glass["y"] + glass["height"] // 2))
            for step in range(1, 12)]
    check("with a bezel between them",
          any(max(p) - min(p) < 40 and max(p) > 90 for p in rail), str(rail))

    # Footage that is not the canvas's own pixels cannot be what the product was
    # looking at, so it is refused rather than stretched.
    Image.new("RGB", (wide // 2, tall // 2), (200, 0, 200)).save(backdrop / "00000.png")
    done = run([str(board), "--frames", str(frames), "--backdrop", str(backdrop),
                "--out", str(out), "--width", str(wide)])
    check("a backdrop that is not the canvas's size fails the build",
          done.returncode != 0 and "backdrop" in done.stderr,
          done.stderr.strip() or "it was accepted")


def the_phone_alone(tmp):
    """The built-in `phone` cut: the bezel's own shape on black, no words, no camera."""
    from PIL import Image
    room = tmp / "phone"
    frames = room / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    board = storyboard(tmp, width=110, height=239, scale=2, chrome="iphone-16-pro-max",
                       canvas={"width": 480, "height": 270}, background="#03070F")
    places = json.loads(run([str(board), "--layout", "--variant", "phone"]).stdout)
    canvas, glass = places["canvas"], places["screen"]
    check("the phone cut is the bezel's own shape, standing up",
          canvas["height"] > 1.8 * canvas["width"] and glass["height"] > 0.9 * canvas["height"]
          and places["camera"] is False, json.dumps(places))
    for index in range(FRAMES):
        Image.new("RGB", (glass["width"], glass["height"]), (0, 200, 0)).save(frames / f"{index:05d}.png")
    (frames / "timeline.json").write_text(json.dumps({
        "fps": FPS, "frames": FRAMES, "width": 110, "height": 239, "scale": 2,
        "canvas": {"width": canvas["width"] / 2, "height": canvas["height"] / 2},
        "chrome": "iphone-16-pro-max", "camera": [],
    }))
    out = room / "film.mp4"
    done = run([str(board), "--frames", str(frames), "--out", str(out),
                "--width", str(canvas["width"]), "--variant", "phone"])
    check("the phone cut becomes a film", done.returncode == 0 and out.exists(),
          done.stderr.strip() or "no file")
    if not out.exists():
        return
    first = Image.open(sorted((frames / "dressed").glob("*.png"))[0]).convert("RGB")
    check("its corners are black, not the storyboard's background",
          first.getpixel((1, 1)) == (0, 0, 0), str(first.getpixel((1, 1))))
    # The card at 0 s would darken the glass; the phone cut has no words.
    middle = first.getpixel((glass["x"] + glass["width"] // 2, glass["y"] + glass["height"] // 2))
    check("and no card covers the glass", middle[1] > 180, str(middle))


def in_the_phone_that_drew_it(tmp):
    """--bezel stands the screen in the phone it was recorded on, whatever bezel the storyboard names."""
    board = storyboard(tmp, width=110, height=239, scale=2, chrome="iphone-16-pro-max",
                       canvas={"width": 480, "height": 270}, background="#03070F")
    named = json.loads(run([str(board), "--layout", "--variant", "phone"]).stdout)
    mini = json.loads(run([str(board), "--layout", "--variant", "phone", "--bezel", "iphone-12-mini"]).stdout)
    check("--bezel replaces the storyboard's phone", mini["chrome"] == "iphone-12-mini"
          and named["chrome"] == "iphone-16-pro-max", f"{named['chrome']} then {mini['chrome']}")
    shape = lambda places: places["canvas"]["width"] / places["canvas"]["height"]
    check("and the cut takes that phone's shape", abs(shape(mini) - 1220 / 2458) < 0.01
          and abs(shape(named) - 1470 / 3000) < 0.01, f"{shape(named):.4f} then {shape(mini):.4f}")
    preview = json.loads(run([str(board), "--layout", "--variant", "preview", "--bezel", "iphone-12-mini"]).stdout)
    check("a cut with no bezel keeps none", preview["chrome"] is None, json.dumps(preview))


def every_cut(tmp):
    """Every device film has the same built-in cuts, each the size its Marcom asset type wants."""
    board = storyboard(tmp, width=440, height=956, scale=2, chrome="iphone-16-pro-max",
                       canvas={"width": 300, "height": 300}, feed={"device_fill": 0.8})
    wants = {"wide": (1920, 1080), "feed": (1080, 1350), "vertical": (1080, 1920), "preview": (880, 1912)}
    for variant, size in wants.items():
        places = json.loads(run([str(board), "--layout", "--variant", variant]).stdout)
        check(f"the {variant} cut is {size[0]}x{size[1]}",
              (places["canvas"]["width"], places["canvas"]["height"]) == size, json.dumps(places))
    preview = json.loads(run([str(board), "--layout", "--variant", "preview"]).stdout)
    check("the preview is the screen alone, no bezel, no camera",
          preview["chrome"] is None and preview["camera"] is False, json.dumps(preview))
    tighter = json.loads(run([str(board), "--layout", "--variant", "feed"]).stdout)["screen"]["height"]
    wide = json.loads(run([str(board), "--layout", "--variant", "vertical"]).stdout)["screen"]["height"]
    check("a storyboard's own block overrides a built-in cut's key", tighter < wide, f"{tighter} vs {wide}")


def turned_sideways(tmp):
    """A product wider than tall stands in the bezel turned a quarter left: an app that runs sideways."""
    from PIL import Image
    room = tmp / "sideways"
    frames = room / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    board = storyboard(tmp, width=239, height=110, scale=2, chrome="iphone-16-pro-max",
                       canvas={"width": 480, "height": 270}, background="#03070F")
    places = json.loads(run([str(board), "--layout", "--variant", "phone"]).stdout)
    canvas, glass = places["canvas"], places["screen"]
    check("a wide product's phone cut is the bezel lying down",
          canvas["width"] > 1.8 * canvas["height"] and glass["width"] > 0.9 * canvas["width"]
          and abs(glass["width"] / glass["height"] - 239 / 110) < 0.02, json.dumps(places))
    for index in range(FRAMES):
        Image.new("RGB", (glass["width"], glass["height"]), (0, 200, 0)).save(frames / f"{index:05d}.png")
    (frames / "timeline.json").write_text(json.dumps({
        "fps": FPS, "frames": FRAMES, "width": 239, "height": 110, "scale": 2,
        "canvas": {"width": canvas["width"] / 2, "height": canvas["height"] / 2},
        "chrome": "iphone-16-pro-max", "camera": [],
    }))
    out = room / "film.mp4"
    done = run([str(board), "--frames", str(frames), "--out", str(out),
                "--width", str(canvas["width"]), "--variant", "phone"])
    check("and becomes a film", done.returncode == 0 and out.exists(), done.stderr.strip() or "no file")
    if not out.exists():
        return
    first = Image.open(sorted((frames / "dressed").glob("*.png"))[0]).convert("RGB")
    middle = first.getpixel((glass["x"] + glass["width"] // 2, glass["y"] + glass["height"] // 2))
    check("with the product filling its glass", middle[1] > 180, str(middle))
    # The Dynamic Island is black on the green glass, near the left edge, and nothing like it on the right.
    row = glass["y"] + glass["height"] // 2
    def darkest(x0, x1):
        return min(sum(first.getpixel((x, row))) for x in range(x0, x1))
    near, far = glass["width"] // 50, glass["width"] // 8
    left = darkest(glass["x"] + near, glass["x"] + far)
    right = darkest(glass["x"] + glass["width"] - far, glass["x"] + glass["width"] - near)
    check("the Dynamic Island is on the left", left < 60 and right > 150, f"left {left}, right {right}")


def a_variants_own_words(tmp):
    """A variant with its own events is told by them, and `words_at` stands its
    step in the app's empty stretch, with the picture around it untouched."""
    from PIL import Image
    own = tmp / "own"
    own.mkdir()
    frames = product(own)
    board = storyboard(own, store={
        "words_at": 0.25, "words_size": 0.1, "camera": False, "chrome": False,
        "events": [{"at": 0.0, "scene": {"place": "a room"}},
                   {"at": 1.0, "step": "Sleep on time.", "seconds": 1.0}]})
    done = run([str(board), "--frames", str(frames), "--out", str(own / "film.mp4"),
                "--width", "480", "--variant", "store"])
    check("a variant with its own events makes a film", done.returncode == 0, done.stderr.strip())
    if done.returncode != 0:
        return

    def picture(index):
        whole = Image.open(frames / "dressed" / f"{index:05d}.png").convert("L")
        return whole.crop((0, whole.height - HEIGHT, whole.width, whole.height))   # under the window bar
    quiet, said = picture(3), picture(15)
    check("the storyboard's own card is not in it", quiet.getextrema()[0] >= 40, str(quiet.getextrema()))
    rows = [y for y in range(said.height) if said.crop((0, y, said.width, y + 1)).getextrema()[1] > 200]
    bar = Image.open(frames / "dressed" / "00015.png").height - HEIGHT
    middle = (bar + (rows[0] + rows[-1]) / 2) / (bar + HEIGHT) if rows else None
    check("its step stands at words_at", middle is not None and abs(middle - 0.25) < 0.04, str(middle))
    below = said.crop((0, said.height // 2, said.width, said.height))
    check("with no dark band over the app", below.getextrema() == quiet.crop((0, said.height // 2, said.width, said.height)).getextrema(),
          str(below.getextrema()))


def refusing(tmp):
    """The film's own rule: what a viewer reads lands on the beat."""
    board = storyboard(tmp, events=[{"at": 0.0, "card": "on", "seconds": 0.4},
                                    {"at": 0.35, "step": "off", "seconds": 0.4}])
    done = run([str(board), "--check"])
    check("a title off the beat fails the build",
          done.returncode != 0 and "grid" in done.stderr,
          done.stderr.strip() or "it was accepted")

    done = run([str(storyboard(tmp)), "--check"])
    check("and a storyboard on the beat passes", done.returncode == 0, done.stderr.strip())

    board = storyboard(tmp, events=[{"at": 0.0, "step": "Tap to follow", "seconds": 0.5},
                                    {"at": 1.0, "do": "follow"}])
    done = run([str(board), "--check"])
    check("a title over the product alone fails the build",
          done.returncode != 0 and "no words" in done.stderr,
          done.stderr.strip() or "it was accepted")


def main():
    if sys.platform != "darwin":
        print("SKIP (the compositor is AppKit, so macOS only)")
        return
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("SKIP (no Pillow, so the frames cannot be made or read back)")
        return

    tmp = Path(tempfile.mkdtemp(prefix="product-video-"))
    print(f"the compositor, over {FRAMES} frames of nothing in particular\n")
    dressing(tmp)
    standing_in_a_room(tmp)
    the_phone_alone(tmp)
    in_the_phone_that_drew_it(tmp)
    every_cut(tmp)
    turned_sideways(tmp)
    a_variants_own_words(tmp)
    refusing(tmp)

    if failures:
        print("\n" + "\n".join(f"  - {f}" for f in failures))
        sys.exit(1)
    print("\nthe film's half is the film's, whatever the product was")


if __name__ == "__main__":
    main()
