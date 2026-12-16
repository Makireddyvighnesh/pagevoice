import unittest
from unittest.mock import Mock

import numpy as np

import engine
from narration import Passage, group_phrases, spoken_text
from playback import pace
from supertonic import RATE, Supertonic, prepare


class NarrationTests(unittest.TestCase):
    def test_follow_up_shares_context(self):
        lines = [
            Passage("Does it matter?", "Intro", False),
            Passage("More than you might think.", "Intro"),
            Passage("There is a cost.", "Intro"),
            Passage("New section.", "Cost"),
        ]
        self.assertEqual(
            list(group_phrases(lines)),
            [
                Passage("Does it matter? More than you might think.", "Intro"),
                *lines[2:],
            ],
        )

    def test_preserve_section_and_limit(self):
        lines = [
            Passage("A.", "A", False),
            Passage("B.", "B", False),
            Passage("X" * 159, "B"),
        ]
        self.assertEqual(list(group_phrases(lines)), lines)
        self.assertEqual(list(group_phrases([])), [])

    def test_decimal_pronunciation(self):
        self.assertEqual(
            prepare(spoken_text("3.2 rounds to 3, an error of −0.20.")),
            "three point two rounds to 3, an error of minus zero point two zero.",
        )
        self.assertEqual(prepare("Release v1.2.3"), "Release v1.2.3")

    def test_preserve_expressive_pause(self):
        signal = np.r_[np.ones(100), np.zeros(610), np.ones(100)]
        result = pace(signal, 1000, 0.24, preserve_phrasing=True)
        np.testing.assert_array_equal(result[: len(signal)], signal)

    def test_one_backend_for_multiple_speakers(self):
        self.assertEqual(engine.backend("super_f5"), engine.backend("super_m2"))
        self.assertEqual(engine.sample_rate("super_f1"), 44100)
        self.assertEqual(engine.sample_rate("amy"), 22050)
        self.assertEqual(engine.sample_rate("af_heart"), 24000)

    def test_number_expansion_bounded(self):
        model = Supertonic.__new__(Supertonic)
        model._render = Mock(return_value=np.ones(100, dtype="float32"))
        text = " ".join(["0.001"] * 30)
        audio, rate = model.speak(text, "super_f5", 1)
        parts = [call.args[0] for call in model._render.call_args_list]
        self.assertEqual(" ".join(parts), prepare(text))
        self.assertTrue(all(len(part) <= 285 for part in parts))
        self.assertEqual(len(audio), 100 * len(parts))
        self.assertEqual(rate, RATE)
