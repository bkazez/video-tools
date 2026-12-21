import importlib.machinery
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
MOD_PATH = os.path.join(ROOT, "bin", "fusion-retime")
loader = importlib.machinery.SourceFileLoader("fusion_retime", MOD_PATH)
spec = importlib.util.spec_from_loader("fusion_retime", loader)
fr = importlib.util.module_from_spec(spec)
loader.exec_module(fr)

SAMPLE_50FPS_COMP = """Composition {
\tCurrentTime = 0,
\tRenderRange = { 0, 3558 },
\tGlobalRange = { -1757, 13374 },
\tCurrentID = 3,
\tHiQ = true,
\tTools = {
\t\tMediaIn1 = Loader {
\t\t\tCustomData = {
\t\t\t\tMediaProps = {
\t\t\t\t\tMEDIA_SRC_FRAME_RATE = 50,
\t\t\t\t\tMEDIA_START_FRAME = -1757,
\t\t\t\t},
\t\t\t},
\t\t\tInputs = {
\t\t\t\tGlobalIn = Input { Value = -1757, },
\t\t\t\tGlobalOut = Input { Value = 13374, },
\t\t\t},
\t\t},
\t\tMediaOut1 = Saver {
\t\t\tInputs = {
\t\t\t\tIndex = Input { Value = "0", },
\t\t\t\tInput = Input {
\t\t\t\t\tSourceOp = "MediaIn1",
\t\t\t\t\tSource = "Output",
\t\t\t\t}
\t\t\t},
\t\t}
\t},
}
"""


def test_parse_native_comp_reads_src_fps_and_ranges():
    info = fr.parse_native_comp(SAMPLE_50FPS_COMP, timeline_fps=25.0)
    assert info["render_start"] == 0
    assert info["render_end"] == 3558
    assert info["src_fps"] == 50.0
    assert info["media_start"] == -1757
    assert info["global_start"] == -1757
    assert info["global_end"] == 13374


def test_build_curve_covers_full_50fps_render_range():
    info = fr.parse_native_comp(SAMPLE_50FPS_COMP, timeline_fps=25.0)
    # Identity warp: query == reference
    ref = [0.0, 100.0]
    qry = [0.0, 100.0]
    # Clip starts at donor_real = 1757/50 = 35.14 s (start_ref=9.4, offset=25.74)
    keys, worst = fr.build_curve(ref, qry, start_ref=9.4, offset=25.74, comp_info=info)
    assert len(keys) == 3559
    assert keys[0][0] == 0 and abs(keys[0][1] - 0.0) < 1e-6
    assert keys[-1][0] == 3558 and abs(keys[-1][1] - 3558.0) < 1e-6
    assert worst < 1e-6


def test_splice_timestretcher_preserves_mediain_and_rewires_mediaout():
    thinned, drift = fr.thin_keys([(0, 0.0), (10, 10.0), (20, 20.0)], every=10)
    assert drift == 0.0
    out = fr.splice_timestretcher(SAMPLE_50FPS_COMP, thinned, interpolate=False)
    assert "MEDIA_SRC_FRAME_RATE = 50" in out
    assert "GlobalIn = Input { Value = -1757, }" in out
    assert "TimeStretcher1 = TimeStretcher {" in out
    assert "TimeStretcher1SourceTime = BezierSpline {" in out
    assert "[20] = { 20.0000, Flags = { Linear = true } }" in out
    # MediaOut1 now reads from TimeStretcher1, not MediaIn1
    media_out = out.split("MediaOut1 = Saver {")[1]
    assert 'SourceOp = "TimeStretcher1"' in media_out
    assert 'SourceOp = "MediaIn1"' not in media_out
