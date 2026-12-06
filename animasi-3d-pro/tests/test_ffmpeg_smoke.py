"""Integration smoke test for FFmpeg muxing, H.264, AAC, and ASS subtitles.

Skipped on machines without FFmpeg/ffprobe; run on any render host with both installed.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


@unittest.skipUnless(FFMPEG and FFPROBE, "memerlukan ffmpeg + ffprobe di PATH")
class FfmpegSmokeTests(unittest.TestCase):
    def test_subtitled_h264_aac_mp4_encodes_and_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subtitle = root / "smoke.ass"
            output = root / "smoke.mp4"
            subtitle.write_text(
                "[Script Info]\nScriptType: v4.00+\nPlayResX: 320\nPlayResY: 180\n"
                "[V4+ Styles]\n"
                "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
                "Style: D,Arial,24,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,2,2,20,20,20,1\n"
                "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
                "Dialogue: 0,0:00:00.00,0:00:01.00,D,,0,0,0,,TEST\n",
                encoding="utf-8",
            )
            subprocess.run(
                [
                    FFMPEG, "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "color=c=orange:s=320x180:d=1:r=24",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "1",
                    "-vf", f"ass={subtitle}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", "-y", str(output),
                ], check=True, capture_output=True, text=True,
            )
            result = subprocess.run(
                [FFPROBE, "-v", "error", "-show_entries", "stream=codec_name", "-show_entries", "format=duration", "-of", "json", str(output)],
                check=True, capture_output=True, text=True,
            )
            report = json.loads(result.stdout)
            codecs = {stream["codec_name"] for stream in report["streams"]}
            self.assertEqual(codecs, {"h264", "aac"})
            self.assertGreaterEqual(float(report["format"]["duration"]), 0.9)
            self.assertGreater(output.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
