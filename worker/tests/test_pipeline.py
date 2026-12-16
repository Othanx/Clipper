import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from worker.clipper_worker import pipeline


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.video = self.root / "source.mp4"
        self.video.write_bytes(b"fake video")
        self.output = self.root / "out"

    @patch("worker.clipper_worker.pipeline.shutil.which", return_value="/usr/bin/tool")
    @patch("worker.clipper_worker.pipeline.analyze", return_value={"duration": 40})
    @patch("worker.clipper_worker.pipeline.transcribe_video")
    def test_pipeline_writes_report_and_caption_sidecars(self, transcribe, analyze, which):
        transcribe.return_value = {
            "engine": "test-asr",
            "segments": [
                {"start": 0, "end": 10, "text": "Here's why this works.",
                 "words": [
                     {"start": 0, "end": 1, "text": "Here's"},
                     {"start": 1, "end": 2, "text": "why"},
                     {"start": 2, "end": 3, "text": "this"},
                     {"start": 3, "end": 4, "text": "works."},
                 ]},
                {"start": 10, "end": 20, "text": "The result is much better."},
            ],
        }
        def fake_render(source, candidate, destination):
            destination.write_bytes(b"fake mp4")
        with patch("worker.clipper_worker.pipeline.render_clip", side_effect=fake_render):
            result = pipeline.process_video(self.video, self.output, top_n=2)

        self.assertEqual(result["selected_count"], 1)
        clip = result["clips"][0]
        self.assertTrue((self.output / clip["file"]).exists())
        srt = (self.output / clip["captions_srt"]).read_text()
        vtt = (self.output / clip["captions_vtt"]).read_text()
        self.assertIn("Here's why this works.", srt)
        self.assertTrue(vtt.startswith("WEBVTT"))
        report = self.output / "clipper-report.json"
        report.write_text(json.dumps(result))
        self.assertTrue(json.loads(report.read_text())["clips"])

    @patch("worker.clipper_worker.pipeline.shutil.which", return_value="/usr/bin/tool")
    @patch("worker.clipper_worker.pipeline.analyze", return_value={"duration": 40})
    @patch("worker.clipper_worker.pipeline.transcribe_video", return_value={"segments": []})
    def test_no_render_returns_empty_clip_files(self, transcribe, analyze, which):
        result = pipeline.process_video(self.video, self.output, render=False)
        self.assertEqual(result["clips"], [])
        self.assertTrue(self.output.exists())

    def test_invalid_top_count_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.process_video(self.video, self.output, top_n=0)


if __name__ == "__main__":
    unittest.main()
