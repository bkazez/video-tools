import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
import scipy.io.wavfile as wavfile

ROOT = Path(__file__).resolve().parents[1]


def load_social_reel():
    path = ROOT / "bin" / "social-reel"
    loader = importlib.machinery.SourceFileLoader("social_reel", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def base_spec():
    return {
        "width": 1080,
        "height": 1920,
        "fps": 25,
        "output": "/tmp/out.mp4",
        "head_fade_in_s": 0.0,
        "anti_click_ms": 6.0,
        "grade": {
            "build": {
                "wb": [0.96, 1.00, 0.89],
                "sat": 1.00,
                "points": [
                    [0, 0], [8, 6], [16, 16], [28, 56], [44, 112],
                    [64, 166], [92, 208], [128, 234], [175, 247], [230, 254], [255, 255],
                ],
                "probes": [
                    {"rgb": [92, 58, 58], "label": "Ben_lit_face"},
                    {"rgb": [118, 111, 118], "label": "Sheet_music_white"},
                ],
            }
        },
        "denoise": {
            "enabled": True,
        },
        "shots": [
            {
                "source": "/tmp/cam.mp4",
                "start": 0.0,
                "duration": 10.0,
                "crop": {"w": 1216, "h": 2160, "x": 1020, "y": 0},
                "pan": {"to_x": 1740, "to_y": 0, "start_s": 2.0, "duration_s": 1.0},
            }
        ],
        "audio": {
            "wav": "/tmp/audio.wav",
            "constant_gain_db": 0.0,
            "true_peak_limit_dbtp": -1.0,
            "tail_fade_s": 2.0,
            "tail_fade_shape": "loudness",
        },
        "picture_fade_out": {"start_s": 6.5, "end_s": 8.5},
        "captions": {
            "font_size": 52,
            "primary_weight": "Semibold",
            "translation_weight": "Light Italic",
            "items": [
                {
                    "id": "c01",
                    "start_s": 0.5,
                    "end_s": 3.5,
                    "lines": ["O kindeke teer,"],
                    "translation": "O tender child,",
                }
            ],
        },
    }


def test_rejects_head_fade_in_and_excess_anticlick():
    sr = load_social_reel()
    spec = base_spec()
    spec["head_fade_in_s"] = 0.5
    with pytest.raises(sr.SpecError, match="NEVER fade in"):
        sr.validate_spec(spec)

    spec2 = base_spec()
    spec2["anti_click_ms"] = 25.0
    with pytest.raises(sr.SpecError, match="anti_click_ms"):
        sr.validate_spec(spec2)


def test_rejects_colored_captions_and_non_myriad_font():
    sr = load_social_reel()
    for bad_color in ("#FFD700", "gold", [255, 220, 80]):
        spec = base_spec()
        spec["captions"]["items"][0]["color"] = bad_color
        with pytest.raises(sr.SpecError, match="Plain white ONLY"):
            sr.validate_spec(spec)

    spec2 = base_spec()
    spec2["captions"]["font_family"] = "Georgia"
    with pytest.raises(sr.SpecError, match="Myriad Pro"):
        sr.validate_spec(spec2)


def test_enforces_equal_size_lighter_weight_translations():
    sr = load_social_reel()
    spec = base_spec()
    spec["captions"]["translation_font_size"] = 35
    with pytest.raises(sr.SpecError, match="exact same font size"):
        sr.validate_spec(spec)

    spec2 = base_spec()
    spec2["captions"]["items"][0]["sub_size"] = 38
    with pytest.raises(sr.SpecError, match="exact same font size"):
        sr.validate_spec(spec2)

    spec3 = base_spec()
    spec3["captions"]["primary_weight"] = "Regular"
    spec3["captions"]["translation_weight"] = "Semibold"
    with pytest.raises(sr.SpecError, match="strictly heavier"):
        sr.validate_spec(spec3)

    spec4 = base_spec()
    spec4["captions"]["primary_weight"] = "Semibold"
    spec4["captions"]["translation_weight"] = "Semibold Italic"
    with pytest.raises(sr.SpecError, match="strictly heavier"):
        sr.validate_spec(spec4)


def test_rejects_hqdn3d_grain_fader_rides_and_missing_stagger():
    sr = load_social_reel()
    spec = base_spec()
    spec["denoise"]["pre_lut"] = "hqdn3d=0:0:5:5"
    with pytest.raises(sr.SpecError, match="hqdn3d"):
        sr.validate_spec(spec)

    spec2 = base_spec()
    spec2["denoise"]["post_lut"] = "noise=alls=8:allf=t"
    with pytest.raises(sr.SpecError, match="noise="):
        sr.validate_spec(spec2)

    spec3 = base_spec()
    spec3["audio"]["fader_rides"] = [{"t": 2.0, "db": -3.0}]
    with pytest.raises(sr.SpecError, match="fader rides"):
        sr.validate_spec(spec3)

    spec4 = base_spec()
    spec4["picture_fade_out"] = {"start_s": 8.0, "end_s": 10.0}
    with pytest.raises(sr.SpecError, match="stagger"):
        sr.validate_spec(spec4)


def test_grade_lut_rejects_high_shadow_slope_and_green_cast(tmp_path):
    sr = load_social_reel()
    # High shadow slope (>= 1.0 on 0..10/255) must fail
    noisy_grade = {
        "build": {
            "wb": [0.96, 1.00, 0.89],
            "sat": 1.00,
            "points": [[0, 0], [8, 14], [44, 116], [128, 225], [255, 255]],
        }
    }
    with pytest.raises(sr.GradeGateError, match="Dark shadow LUT slope"):
        sr.build_and_verify_grade_lut(noisy_grade, str(tmp_path))

    # Green cast on white sheet music must fail
    green_grade = {
        "build": {
            "wb": [0.88, 1.00, 0.86],
            "sat": 1.00,
            "points": [[0, 0], [8, 6], [16, 12], [110, 155], [255, 255]],
            "probes": [{"rgb": [190, 192, 190], "label": "white_sheet_music"}],
        }
    }
    with pytest.raises(sr.GradeGateError, match="green cast"):
        sr.build_and_verify_grade_lut(green_grade, str(tmp_path))

    # Clean grade passes and writes .cube
    clean = sr.build_and_verify_grade_lut(base_spec()["grade"], str(tmp_path))
    assert clean["shadow_max_slope"] < 1.0
    assert os.path.isfile(clean["grade_lut"])


def test_caption_rendering_equal_size_achromatic_and_safe_zone(tmp_path):
    sr = load_social_reel()
    spec = base_spec()
    res = sr.render_captions(spec, str(tmp_path / "caps_ok"))
    assert len(res["items"]) == 1
    item = res["items"][0]
    assert item["font_size"] == 52
    assert item["bbox"]["x_left"] >= 90
    assert item["bbox"]["x_right"] <= 940
    assert item["bbox"]["y_bottom"] <= 1480

    # Verify PNG is strictly achromatic (plain white + neutral black shadow only)
    arr = np.asarray(Image.open(item["path"]).convert("RGBA"))
    vis = arr[..., 3] > 0
    rgb = arr[vis, :3].astype(np.int16)
    assert np.max(np.abs(rgb[:, 0] - rgb[:, 1])) == 0
    assert np.max(np.abs(rgb[:, 1] - rgb[:, 2])) == 0

    # Verify equal-size lighter-weight actually renders lighter stroke weight
    spec_primary = base_spec()
    spec_primary["captions"]["items"] = [
        {"id": "p", "start_s": 0.5, "end_s": 2.0, "lines": ["O tender child,"]}
    ]
    spec_trans = base_spec()
    spec_trans["captions"]["primary_weight"] = "Bold"
    spec_trans["captions"]["items"] = [
        {"id": "t", "start_s": 0.5, "end_s": 2.0, "lines": ["O tender child,"], "translation": "O tender child,"}
    ]
    # Directly compare rendered ink of Semibold vs Light Italic at the exact same size 52
    f_semi, _, _ = sr.find_myriad_font("Semibold", 52)
    f_light, _, _ = sr.find_myriad_font("Light Italic", 52)
    from PIL import ImageDraw
    inks = []
    for fnt in (f_semi, f_light):
        im = Image.new("L", (600, 120), 0)
        ImageDraw.Draw(im).text((10, 10), "O tender child,", font=fnt, fill=255)
        inks.append(int((np.asarray(im) > 128).sum()))
    assert inks[0] > inks[1] * 1.4, f"Expected Semibold ink ({inks[0]}) >> Light Italic ink ({inks[1]})"

    # Over-wide caption must FAIL safe-zone gate before encoding
    spec_wide = base_spec()
    spec_wide["captions"]["items"][0]["lines"] = [
        "This caption line is deliberately way too long to ever fit inside the Instagram Reels safe zone"
    ]
    with pytest.raises(sr.CaptionGateError, match="violates IG Reels safe zone"):
        sr.render_captions(spec_wide, str(tmp_path / "caps_wide"))

    # Too-low caption must FAIL safe-zone gate
    spec_low = base_spec()
    spec_low["captions"]["anchor_y"] = 1520
    with pytest.raises(sr.CaptionGateError, match="violates IG Reels safe zone"):
        sr.render_captions(spec_low, str(tmp_path / "caps_low"))


def test_glyph_coverage_gate_blocks_missing_tofu_glyphs(tmp_path):
    sr = load_social_reel()
    # U+2026 horizontal ellipsis is missing from MyriadVariableConcept (caused 'an☒' / 're from☒')
    # and U+2603 snowman is missing from every Myriad Pro face — both must fail loud!
    for bad_text in ("Je doekjes zijn van…", "Happy holidays ☃"):
        spec = base_spec()
        spec["captions"]["items"][0]["lines"] = [bad_text]
        with pytest.raises(sr.CaptionGateError, match="missing glyph"):
            sr.render_captions(spec, str(tmp_path / "caps_missing"))

    # Missing glyph in translation line must ALSO fail loud!
    spec_t = base_spec()
    spec_t["captions"]["items"][0]["translation"] = "Your swaddling cloths are from…"
    with pytest.raises(sr.CaptionGateError, match="U\\+2026"):
        sr.render_captions(spec_t, str(tmp_path / "caps_missing_trans"))

    # Valid ASCII three-dot ellipsis + em-dash + curly quotes must PASS cleanly!
    spec_ok = base_spec()
    spec_ok["captions"]["items"][0]["lines"] = ["Je doekjes zijn van..."]
    spec_ok["captions"]["items"][0]["translation"] = "Your swaddling cloths are from..."
    res = sr.render_captions(spec_ok, str(tmp_path / "caps_valid_ellipsis"))
    assert len(res["items"]) == 1


def test_filtergraph_applies_atadenoise_before_virtual_pan_and_linear_fade(tmp_path):
    sr = load_social_reel()
    spec = base_spec()
    fade_raw = str(tmp_path / "fade.raw")
    n_frames, _ = sr.generate_linear_fade_raw(10.0, 25.0, spec["picture_fade_out"], fade_raw)
    assert n_frames == 250
    arr = np.frombuffer(Path(fade_raw).read_bytes(), dtype="<u2").reshape(n_frames, 2, 2, 3)
    # Frame 0 = 100% brightness (zero head fade-in)
    assert int(arr[0, 0, 0, 0]) == 65535
    # Frame at 6.5 s (162) still 100%, midpoint 7.5 s (187) = 0.5^0.45 * 65535 (~48000), end >=8.5 s (213+) = 0
    assert int(arr[162, 0, 0, 0]) == 65535
    mid = int(arr[187, 0, 0, 0])
    assert 46000 < mid < 50000
    assert int(arr[213, 0, 0, 0]) == 0

    _inputs, fg, _out = sr.build_ffmpeg_plan(
        spec,
        {"base_lut": None, "grade_lut": "/tmp/g.cube"},
        {"scrim": "/tmp/scrim.png", "items": [{"id": "c01", "path": "/tmp/c01.png", "start_s": 0.5, "end_s": 3.5}]},
        fade_raw,
        "/tmp/audio.wav",
        "/tmp/out.mp4",
    )
    # Static enclosing box (1216 + (1740-1020) = 1936) is cropped FIRST, then atadenoise, THEN dynamic pan crop!
    shot0 = fg.splitlines()[0]
    assert "crop=1936:2160:1020:0" in shot0
    ata_idx = shot0.rfind("atadenoise=")
    pan_idx = shot0.find("crop=1216:2160:x=")
    assert 0 < ata_idx < pan_idx, f"Expected atadenoise before pan crop in: {shot0}"
    assert "hqdn3d" not in fg
    assert "blend=all_mode=multiply" in fg
    assert "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" in fg

    # Auto-scrim merges close captions and leaves instrumental gaps uncovered
    spec_auto = base_spec()
    spec_auto["captions"]["scrim"] = {"enabled": True, "merge_gap_s": 1.0, "pad_s": 0.1}
    _in2, fg2, _out2 = sr.build_ffmpeg_plan(
        spec_auto,
        {"base_lut": None, "grade_lut": None},
        {
            "scrim": "/tmp/scrim.png",
            "items": [
                {"id": "c01", "path": "/tmp/c01.png", "start_s": 0.5, "end_s": 2.0},
                {"id": "c02", "path": "/tmp/c02.png", "start_s": 2.4, "end_s": 4.0},
                {"id": "c03", "path": "/tmp/c03.png", "start_s": 7.0, "end_s": 8.0},
            ],
        },
        fade_raw,
        "/tmp/audio.wav",
        "/tmp/out.mp4",
    )
    assert "between(t,0.400,4.100)+between(t,6.900,8.100)" in fg2

    # Continuo span mismatch caught early
    spec_bad_cno = base_spec()
    spec_bad_cno["audio"] = {
        "continuo": {"project": "/tmp/p.cno", "sequence": "Part 2", "from_s": 100.0, "to_s": 105.0}
    }
    with pytest.raises(sr.SpecError, match="does not match total shots duration"):
        sr.validate_spec(spec_bad_cno)


def test_camera_path_enforces_atadenoise_before_subpixel_zoompan(tmp_path):
    sr = load_social_reel()
    spec = base_spec()
    spec["shots"] = [
        {
            "source": "/tmp/cam.mp4",
            "start": 0.0,
            "duration": 10.0,
            "camera_path": {
                "canvas": {"w": 2250, "h": 2160, "x": 720, "y": 0},
                "keyframes": [
                    {"t": 0.0, "x": 760, "y": 240, "w": 864},
                    {"t": 4.0, "x": 760, "y": 240, "w": 864},
                    {"t": 7.0, "x": 1740, "y": 0, "w": 1215},
                    {"t": 10.0, "x": 1740, "y": 0, "w": 1215},
                ],
            },
        }
    ]
    sr.validate_spec(spec)
    fade_raw = str(tmp_path / "fade.raw")
    sr.generate_linear_fade_raw(10.0, 25.0, spec["picture_fade_out"], fade_raw)
    _in, fg, _out = sr.build_ffmpeg_plan(
        spec,
        {"base_lut": None, "grade_lut": "/tmp/g.cube"},
        {"scrim": None, "items": []},
        fade_raw,
        "/tmp/audio.wav",
        "/tmp/out.mp4",
    )
    shot0 = fg.splitlines()[0]
    assert "crop=2250:2160:720:0" in shot0
    assert "pad=2250:4000:0:0:black" in shot0
    ata_idx = shot0.rfind("atadenoise=")
    zp_idx = shot0.find("zoompan=z=")
    assert 0 < ata_idx < zp_idx, f"Expected atadenoise before zoompan in: {shot0}"
    assert "d=1:s=1080x1920:fps=25" in shot0


def test_leading_silence_gate_and_no_trim_bandaid(tmp_path):
    sr = load_social_reel()
    # 1. Reject --trim band-aid on audio.continuo
    spec_trim = base_spec()
    spec_trim["audio"] = {
        "continuo": {
            "project": "/tmp/p.cno",
            "sequence": "Part 2",
            "from_s": 100.0,
            "to_s": 110.0,
            "trim": {"Vln": -4.0},
        }
    }
    with pytest.raises(sr.SpecError, match="--trim band-aids"):
        sr.validate_spec(spec_trim)

    # 2. Leading silence gate: 500 ms dead air MUST fail loud
    rate = 48000
    t = np.arange(int(2.0 * rate), dtype=np.float64) / rate
    tone = 0.25 * np.sin(2.0 * np.pi * 440.0 * t)
    dead = np.zeros_like(tone)
    dead[int(0.5 * rate):] = tone[int(0.5 * rate):]
    wav_dead = tmp_path / "dead_head.wav"
    wavfile.write(str(wav_dead), rate, np.stack([dead, dead], axis=1).astype(np.float32))
    assert sr.measure_leading_silence_ms(str(wav_dead)) >= 480.0
    with pytest.raises(sr.ReelError, match="Leading dead air"):
        sr._check_leading_silence_gate(str(wav_dead), {})

    # 3. Immediate onset (20 ms pre-onset) MUST pass cleanly
    imm = np.zeros_like(tone)
    imm[int(0.02 * rate):] = tone[int(0.02 * rate):]
    wav_imm = tmp_path / "immediate.wav"
    wavfile.write(str(wav_imm), rate, np.stack([imm, imm], axis=1).astype(np.float32))
    lead_ms = sr._check_leading_silence_gate(str(wav_imm), {})
    assert lead_ms <= 50.0


def test_continuo_master_region_direct_render_no_tmp_copy(tmp_path, monkeypatch):
    sr = load_social_reel()
    real_proj = tmp_path / "RealConcert.cno"
    real_proj.write_bytes(b"mock-cno")

    # 1. Reject throwaway /tmp mix config in audio.continuo
    spec_bad = base_spec()
    spec_bad["audio"] = {
        "continuo": {
            "project": str(real_proj),
            "sequence": "Part 2",
            "from_s": 0.0,
            "to_s": 10.0,
            "mix": {"from_s": 0.0, "to_s": 10.0, "lead": "Voc"},
        }
    }
    with pytest.raises(sr.SpecError, match="Never run throwaway cno mix"):
        sr.validate_spec(spec_bad)

    # 2. Accept Master sequence region directly from real .cno project
    spec_ok = base_spec()
    spec_ok["audio"] = {
        "continuo": {
            "project": str(real_proj),
            "sequence": "Master",
            "region": "Lehrer - A Christmas Carol (Reel)",
        },
        "constant_gain_db": 0.0,
        "true_peak_limit_dbtp": -1.0,
    }
    sr.validate_spec(spec_ok)

    # 3. Mock `cno` on PATH and prove prepare_audio renders DIRECTLY from real_proj (no work.cno clone, no fade --out post-patch!)
    bin_dir = tmp_path / "mockbin"
    bin_dir.mkdir()
    call_log = tmp_path / "cno_calls.log"
    mock_cno = bin_dir / "cno"
    mock_cno.write_text(
        f"""#!/usr/bin/env python3
import sys, numpy as np
from scipy.io import wavfile
with open({str(call_log)!r}, "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
if sys.argv[1] == "render":
    out_idx = sys.argv.index("--out") + 1
    out_wav = sys.argv[out_idx]
    rate = 48000
    t = np.arange(int(2.0 * rate), dtype=np.float64) / rate
    sig = 0.25 * np.sin(2.0 * np.pi * 440.0 * t)
    # Smooth native tail fade on last 0.5s
    fade = np.linspace(1.0, 0.0, int(0.5 * rate))
    sig[-len(fade):] *= fade
    wavfile.write(out_wav, rate, np.stack([sig, sig], axis=1).astype(np.float32))
    sys.exit(0)
if sys.argv[1] == "fade":
    # Must ONLY be verification (`--tail`, NEVER `--out` post-patching!)
    assert "--out" not in sys.argv, f"Unexpected post-patch fade: {{sys.argv}}"
    sys.exit(0)
sys.exit(1)
"""
    )
    mock_cno.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")

    work_dir = tmp_path / "work"
    work_dir.mkdir()
    out_wav = sr.prepare_audio(spec_ok, str(work_dir))
    assert os.path.isfile(out_wav)
    # Prove NO /tmp clone of the .cno project was ever created!
    assert not (work_dir / "work.cno").exists()
    calls = call_log.read_text().splitlines()
    assert len(calls) == 2
    assert f"render {real_proj.resolve()} --sequence Master --region Lehrer - A Christmas Carol (Reel)" in calls[0]
    assert calls[1].startswith("fade ") and "--tail" in calls[1] and "--out" not in calls[1]


def test_end_to_end_synthetic_render_verify_and_atomic_inode(tmp_path):
    sr = load_social_reel()
    src_mp4 = tmp_path / "source.mp4"
    src_wav = tmp_path / "source.wav"
    out_mp4 = tmp_path / "delivered.mp4"

    # Pre-create destination file to prove atomic delivery replaces it with a NEW inode
    out_mp4.write_bytes(b"old-content")
    old_inode = out_mp4.stat().st_ino

    # Create a tiny clean 4-second 1920x1080 25fps test video (smooth color gradient, zero noise)
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=#38424c:s=1920x1080:r=25:d=4.0",
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(src_mp4),
        ],
        check=True,
    )

    # Create 4-second stereo 48 kHz sine tone WAV
    t = np.arange(int(4.0 * 48000), dtype=np.float64) / 48000.0
    tone = 0.25 * np.sin(2.0 * np.pi * 440.0 * t)
    stereo = np.stack([tone, tone], axis=1).astype(np.float32)
    wavfile.write(str(src_wav), 48000, stereo)

    spec = {
        "width": 1080,
        "height": 1920,
        "fps": 25,
        "output": str(out_mp4),
        "head_fade_in_s": 0.0,
        "anti_click_ms": 6.0,
        "grade": {
            "build": {
                "wb": [1.0, 1.0, 1.0],
                "sat": 1.0,
                "points": [[0, 0], [10, 8], [128, 128], [255, 255]],
            }
        },
        "denoise": {"enabled": True},
        "shots": [
            {
                "source": str(src_mp4),
                "start": 0.0,
                "duration": 4.0,
                "crop": {"w": 608, "h": 1080, "x": 656, "y": 0},
            }
        ],
        "audio": {
            "wav": str(src_wav),
            "constant_gain_db": 0.0,
            "true_peak_limit_dbtp": -1.0,
            "tail_fade_s": 1.5,
            "tail_fade_shape": "loudness",
        },
        "picture_fade_out": {"start_s": 2.0, "end_s": 3.0},
        "captions": {
            "font_size": 52,
            "primary_weight": "Semibold",
            "translation_weight": "Light Italic",
            "scrim": {"enabled": True, "start_s": 0.2, "end_s": 1.8},
            "items": [
                {
                    "id": "c01",
                    "start_s": 0.2,
                    "end_s": 1.8,
                    "lines": ["O kindeke teer,"],
                    "translation": "O tender child,",
                }
            ],
        },
        "encode": {"preset": "veryfast", "crf": 18},
        "verify": {"noise_at_s": [0.8]},
    }

    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec))

    res = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "social-reel"), str(spec_path), "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    report = json.loads(res.stdout)
    assert out_mp4.is_file()
    assert out_mp4.stat().st_ino != old_inode, "Atomic delivery must replace with a fresh inode!"
    assert report["verify"]["ffprobe"]["dar"] == "9:16"
    assert report["verify"]["ffprobe"]["pix_fmt"] == "yuv420p"
    assert report["verify"]["faststart"]["moov_offset"] < report["verify"]["faststart"]["mdat_offset"]
    assert report["verify"]["ebur128"]["true_peak_dbfs"] <= -0.9
    assert report["verify"]["frame_noise"][0]["luma_pct"] < 0.50
