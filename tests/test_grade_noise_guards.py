import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    path = ROOT / "bin" / name
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_build_grade_lut_flags_wb_multiplied_noise_gain(tmp_path):
    cube = tmp_path / "noisy.cube"
    res = subprocess.run(
        [
            sys.executable, str(ROOT / "bin" / "build-grade-lut"),
            "--wb", "0.75,1.0,1.72",
            "--point", "0:0", "--point", "20:15", "--point", "60:115",
            "--point", "140:205", "--point", "255:255",
            "--out", str(cube),
        ],
        capture_output=True, text=True, check=True,
    )
    assert "HIGH NOISE GAIN" in res.stdout
    assert "WARNING: peak channel noise gain" in res.stdout


def test_build_grade_lut_passes_controlled_noise_gain(tmp_path):
    cube = tmp_path / "clean.cube"
    res = subprocess.run(
        [
            sys.executable, str(ROOT / "bin" / "build-grade-lut"),
            "--wb", "0.95,1.0,1.15",
            "--point", "0:0", "--point", "24:18", "--point", "80:95",
            "--point", "160:185", "--point", "255:255",
            "--out", str(cube),
        ],
        capture_output=True, text=True, check=True,
    )
    assert "HIGH NOISE GAIN" not in res.stdout
    assert "WARNING:" not in res.stdout


def test_frame_noise_verdict_catches_chroma_blowup():
    fn = load_script("frame-noise")
    assert "HEAVY CHROMA NOISE" in fn.verdict(1.10, 1.26)
    assert "visible chroma noise" in fn.verdict(0.95, 0.85)
    clean = fn.verdict(0.40, 0.35)
    assert clean.startswith("clean")
    assert "CHROMA" not in clean.upper()


def test_build_grade_lut_flags_green_cast_and_underexposed_skin(tmp_path):
    cube = tmp_path / "green_dark.cube"
    res = subprocess.run(
        [
            sys.executable, str(ROOT / "bin" / "build-grade-lut"),
            "--wb", "0.90,1.00,0.88",
            "--point", "0:0", "--point", "16:14", "--point", "128:135", "--point", "255:255",
            "--probe", "210,200,210:white_paper",
            "--probe", "130,115,95:lit_face",
            "--out", str(cube),
        ],
        capture_output=True, text=True, check=True,
    )
    assert "white_paper has a green cast" in res.stdout
    assert "lit_face is underexposed" in res.stdout
    assert "pushes green above both R and B" in res.stdout


def test_build_grade_lut_passes_neutral_white_and_lit_skin(tmp_path):
    cube = tmp_path / "honest.cube"
    res = subprocess.run(
        [
            sys.executable, str(ROOT / "bin" / "build-grade-lut"),
            "--wb", "0.98,0.96,1.04",
            "--point", "0:0", "--point", "16:15", "--point", "110:155",
            "--point", "180:215", "--point", "255:255",
            "--probe", "190,192,180:white_paper",
            "--probe", "145,115,90:lit_face",
            "--out", str(cube),
        ],
        capture_output=True, text=True, check=True,
    )
    assert "WARNING:" not in res.stdout


def test_build_grade_lut_flags_crushed_blacks_and_passes_clean_floor(tmp_path):
    bad_cube = tmp_path / "crushed.cube"
    res_bad = subprocess.run(
        [
            sys.executable, str(ROOT / "bin" / "build-grade-lut"),
            "--wb", "1.0,1.0,1.0",
            "--point", "0:0", "--point", "16:6", "--point", "128:150", "--point", "255:255",
            "--probe", "16,16,16:black_jacket",
            "--out", str(bad_cube),
        ],
        capture_output=True, text=True, check=True,
    )
    assert "WARNING: dark shadows crushed" in res_bad.stdout
    assert "black_jacket has crushed blacks" in res_bad.stdout

    good_cube = tmp_path / "sculpted.cube"
    res_good = subprocess.run(
        [
            sys.executable, str(ROOT / "bin" / "build-grade-lut"),
            "--wb", "1.0,1.0,1.0",
            "--point", "0:14", "--point", "16:28", "--point", "128:165", "--point", "255:255",
            "--probe", "16,16,16:black_jacket",
            "--out", str(good_cube),
        ],
        capture_output=True, text=True, check=True,
    )
    assert "crushed" not in res_good.stdout
    assert "WARNING:" not in res_good.stdout
