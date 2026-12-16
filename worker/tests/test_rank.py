import unittest

from worker.clipper_worker.rank import rank_candidates, score_candidate


class RankingTests(unittest.TestCase):
    def test_missing_features_are_neutral(self):
        result = score_candidate({})
        self.assertEqual(result["score"], 50.0)
        self.assertEqual(result["confidence"], "low")

    def test_perfect_features_score_one_hundred(self):
        names = ("hook_strength", "context_completeness", "semantic_interest",
                 "audio_dynamics", "visual_activity", "payoff_value", "preference_match")
        self.assertEqual(score_candidate({name: 1 for name in names})["score"], 100.0)

    def test_invalid_feature_rejected(self):
        with self.assertRaises(ValueError):
            score_candidate({"hook_strength": 1.2})

    def test_rank_is_stable_and_descending(self):
        candidates = [
            {"start": 10, "features": {"hook_strength": 0.2}},
            {"start": 20, "features": {"hook_strength": 0.9}},
            {"start": 5, "features": {"hook_strength": 0.9}},
        ]
        ranked = rank_candidates(candidates)
        self.assertEqual([item["start"] for item in ranked], [5, 20, 10])


if __name__ == "__main__":
    unittest.main()
