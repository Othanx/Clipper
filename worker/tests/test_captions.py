import unittest

from worker.clipper_worker.captions import build_caption_cues, render_srt, render_vtt


class CaptionTests(unittest.TestCase):
    def test_word_timestamps_become_clip_relative_cues(self):
        segments = [{
            "start": 5.0, "end": 7.0, "text": "Hello there.",
            "words": [
                {"start": 5.0, "end": 5.4, "text": "Hello"},
                {"start": 5.5, "end": 6.0, "text": "there."},
            ],
        }]
        cues = build_caption_cues(segments, clip_start=5.0, clip_end=7.0)
        self.assertEqual(cues[0]["start"], 0.0)
        self.assertEqual(cues[0]["text"], "Hello there.")
        self.assertIn("00:00:00,000", render_srt(cues))
        self.assertTrue(render_vtt(cues).startswith("WEBVTT"))

    def test_fallback_to_segment_timing(self):
        cues = build_caption_cues([{"start": 2, "end": 4, "text": "A full sentence."}])
        self.assertEqual(cues[0]["text"], "A full sentence.")

    def test_clip_window_excludes_outside_words(self):
        segments = [{"start": 0, "end": 8, "text": "one two three", "words": [
            {"start": 0, "end": 1, "text": "one"},
            {"start": 3, "end": 4, "text": "two"},
            {"start": 7, "end": 8, "text": "three"},
        ]}]
        cues = build_caption_cues(segments, clip_start=2, clip_end=6)
        self.assertEqual([cue["text"] for cue in cues], ["two"])


if __name__ == "__main__":
    unittest.main()
