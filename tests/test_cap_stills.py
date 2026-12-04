#!/usr/bin/env python3
"""cap-stills cuts holds to --max, and with --fit shortens them further until the film fits.

    python3 tests/test_cap_stills.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "bin" / "cap-stills"
failures = []


def check(label, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}{'' if ok else '  -- ' + detail}")
    if not ok:
        failures.append(label)


def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True, check=True).stdout)


with tempfile.TemporaryDirectory() as tmp:
    src = f"{tmp}/src.mp4"
    # 2 s moving, 6 s still, 2 s moving, 6 s still: 16 s, of which 4 s move.
    parts = []
    for i, (kind, seconds) in enumerate([("move", 2), ("still", 6), ("move", 2), ("still", 6)]):
        part = f"{tmp}/{i}.mp4"
        source = f"testsrc2=size=320x240:rate=60:duration={seconds}" if kind == "move" else \
            f"color=c=gray:size=320x240:rate=60:duration={seconds}"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", part], check=True)
        parts.append(part)
    listing = Path(tmp) / "parts.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", src],
                   check=True)

    def run(*flags):
        out = f"{tmp}/out.mp4"
        done = subprocess.run([sys.executable, str(TOOL), src, out, *flags], capture_output=True, text=True)
        return done.returncode, (duration(out) if done.returncode == 0 else None), done.stderr

    code, length, err = run("--max", "3")
    check("--max 3 keeps 3 s of each hold", code == 0 and abs(length - 10) < 0.3, f"{code} {length} {err}")
    code, length, err = run("--max", "3", "--fit", "8")
    check("--fit 8 shortens the holds to 2 s", code == 0 and abs(length - 8) < 0.3, f"{code} {length} {err}")
    code, length, err = run("--max", "3", "--fit", "12")
    check("--fit longer than the film at --max leaves --max", code == 0 and abs(length - 10) < 0.3,
          f"{code} {length} {err}")
    code, length, err = run("--max", "3", "--fit", "5")
    check("--fit that needs holds under --min-hold fails", code != 0 and "--fit" in err, f"{code} {length} {err}")

sys.exit(1 if failures else 0)
