import importlib.machinery
import importlib.util
import os
import subprocess
import tempfile
import unittest

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(REPO, "bin", "video-fade")


def load_module():
    loader = importlib.machinery.SourceFileLoader("video_fade", TOOL)
    spec = importlib.util.spec_from_loader("video_fade", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


vf = load_module()


class VideoFadeMathTest(unittest.TestCase):
    def test_linear_light_midpoint_not_gamma_half(self):
        # At halfway through a linear-light cosine fade (g = 0.5), Rec.709 code
        # value for white (255) must be 255 * 0.5^(1/2.4) ~= 191, NOT 128.
        lut = vf.linear_s_lut(0.5, gamma=2.4)
        self.assertGreaterEqual(int(lut[255]), 189)
        self.assertLessEqual(int(lut[255]), 193)
        self.assertNotAlmostEqual(int(lut[255]), 128, delta=40)

    def test_cosine_s_curve_endpoints_and_symmetry(self):
        # 2.0s fade starting at 1.0s @ 25 fps
        self.assertAlmostEqual(vf.frame_gain(0, 25, fade_out_start=1.0, fade_out_dur=2.0), 1.0)
        self.assertAlmostEqual(vf.frame_gain(25, 25, fade_out_start=1.0, fade_out_dur=2.0), 1.0)
        g25 = vf.frame_gain(37.5, 25, fade_out_start=1.0, fade_out_dur=2.0)
        g50 = vf.frame_gain(50, 25, fade_out_start=1.0, fade_out_dur=2.0)
        g75 = vf.frame_gain(62.5, 25, fade_out_start=1.0, fade_out_dur=2.0)
        self.assertAlmostEqual(g50, 0.5, places=6)
        self.assertAlmostEqual(g25 + g75, 1.0, places=6)
        self.assertGreater(g25, 0.84)  # gentle ease-out (0.8536)
        self.assertLess(g75, 0.16)     # gentle feather into black (0.1464)
        self.assertEqual(vf.frame_gain(75, 25, fade_out_start=1.0, fade_out_dur=2.0), 0.0)
        self.assertEqual(vf.frame_gain(90, 25, fade_out_start=1.0, fade_out_dur=2.0), 0.0)


class VideoFadeEndToEndTest(unittest.TestCase):
    def test_fade_bt709_pcm_and_atomic_inode(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "src.mov")
            wav = os.path.join(td, "audio.wav")
            out = os.path.join(td, "master.mov")

            # Generate 3.0s solid-white 320x180 @ 25fps Rec.709 video + 3.0s 24-bit PCM WAV
            subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "color=c=white:s=320x180:r=25:d=3.0",
                "-c:v", "prores_ks", "-profile:v", "1", "-pix_fmt", "yuv422p10le",
                src,
            ], check=True)
            subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3.0",
                "-ac", "2", "-c:a", "pcm_s24le", wav,
            ], check=True)

            # Seed an existing file at target path to prove atomic inode replacement
            with open(out, "wb") as f:
                f.write(b"old-content")
            old_ino = os.stat(out).st_ino

            res = vf.fade_video(
                src, out,
                fade_out_start=1.0, fade_out_dur=1.2,
                audio_path=wav, close_qt=False, open_after=False,
            )
            new_ino = os.stat(out).st_ino
            self.assertNotEqual(new_ino, old_ino, "must replace target atomically onto a fresh inode")
            self.assertEqual(res["frames"], 75)

            streams = vf.probe_streams(out)
            v = next(s for s in streams if s["codec_type"] == "video")
            a = next(s for s in streams if s["codec_type"] == "audio")
            self.assertEqual(v["color_primaries"], "bt709")
            self.assertEqual(v["color_transfer"], "bt709")
            self.assertEqual(v["color_space"], "bt709")
            self.assertEqual(a["codec_name"], "pcm_s24le")

            # Decode RGB frames and verify pre-fade white, linear-light midpoint, and post-fade black
            raw = subprocess.check_output([
                "ffmpeg", "-v", "error", "-i", out, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
            ])
            frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 180, 320, 3)
            self.assertEqual(len(frames), 75)
            pre_mean = float(frames[10].mean())    # t=0.40s (untouched white)
            mid_mean = float(frames[40].mean())    # t=1.60s (u=0.50 -> linear 50% ~= 191)
            post_mean = float(frames[65].mean())   # t=2.60s (held black)
            self.assertGreater(pre_mean, 245.0)
            self.assertGreater(mid_mean, 175.0)
            self.assertLess(mid_mean, 205.0)
            self.assertLess(post_mean, 2.0)


if __name__ == "__main__":
    unittest.main()
