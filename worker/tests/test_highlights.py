import unittest

from worker.clipper_worker.highlights import propose_highlights, transcript_features


class TranscriptHighlightTests(unittest.TestCase):
    def test_features_are_bounded(self):
        features = transcript_features("Here's why this matters. The result is 20% better.", 25)
        self.assertTrue(all(0 <= value <= 1 for value in features.values()))
        self.assertGreater(features["hook_strength"], 0.5)

    def test_proposals_are_ranked_and_keep_timestamps(self):
        segments = [
            {"start": 0, "end": 8, "text": "Here's why this matters."},
            {"start": 8, "end": 17, "text": "The reason is simple because the result changed everything."},
            {"start": 17, "end": 28, "text": "That means you can use this lesson today."},
        ]
        proposals = propose_highlights(segments)
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]["start"], 0)
        self.assertEqual(proposals[0]["end"], 28)
        self.assertIn("ranking", proposals[0])

    def test_short_segments_do_not_make_a_clip(self):
        self.assertEqual(propose_highlights([{"start": 0, "end": 5, "text": "Short."}]), [])


if __name__ == "__main__":
    unittest.main()
