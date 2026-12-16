"""ui-test-film: the App Store's cut keeps the shape of the app it films."""
import importlib.machinery
import importlib.util
import pathlib
import subprocess

import pytest

TOOL = pathlib.Path(__file__).resolve().parent.parent / "bin/ui-test-film"
loader = importlib.machinery.SourceFileLoader("ui_test_film", str(TOOL))
film = importlib.util.module_from_spec(importlib.util.spec_from_loader("ui_test_film", loader))
loader.exec_module(film)


@pytest.mark.parametrize("recorded, sold", [("1320x2868", "886,1920"), ("2868x1320", "1920,886")])
def test_the_store_film_is_the_apps_way_up(tmp_path, recorded, sold):
    path = tmp_path / "preview.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size={recorded}:rate=30:duration=1",
                    "-pix_fmt", "yuv420p", path], check=True)
    film.store_preview(path)
    shape = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip()
    assert shape == sold


def test_a_film_of_another_shape_is_refused():
    with pytest.raises(SystemExit, match="not the shape"):
        film.store_size(1920, 1080)
