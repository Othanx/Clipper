import unittest
from types import SimpleNamespace

from worker.clipper_worker.transcribe import serialize_segments


class TranscriptionSerializationTests(unittest.TestCase):
    def test_segment_and_word_timestamps_are_json_safe(self):
        word = SimpleNamespace(start=1.23456, end=1.67891, word=" hello", probability=0.98765)
        segment = SimpleNamespace(
            start=1.0, end=2.0, text=" hello world ", avg_logprob=-0.12345,
            no_speech_prob=0.01234, words=[word],
        )
        result = serialize_segments([segment])
        self.assertEqual(result[0]["text"], "hello world")
        self.assertEqual(result[0]["words"][0]["start"], 1.235)
        self.assertEqual(result[0]["words"][0]["text"], " hello")

    def test_missing_word_timings_are_supported(self):
        segment = SimpleNamespace(
            start=0, end=1, text="test", avg_logprob=0, no_speech_prob=0, words=None,
        )
        self.assertEqual(serialize_segments([segment])[0]["words"], [])


if __name__ == "__main__":
    unittest.main()
