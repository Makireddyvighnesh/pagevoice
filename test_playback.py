import unittest
import weakref
from unittest.mock import Mock, patch

import numpy as np

from narration import Passage
from playback import Playback, pace


class Finished(Exception):
    """Exit the device loop after it drains the final test block."""


class AudioTests(unittest.TestCase):
    def test_idle_unloads_and_reloads_at_five_minutes(self):
        audio = Playback([Passage("One."), Passage("Two.")])
        audio.seek(0, "amy", 1)
        sessions = []
        now = 10

        class Session:
            pass

        def load(name):
            session = Session()
            sessions.append(weakref.ref(session))
            return session

        def generate(session, text, speed):
            audio.paused = True
            return np.ones(200, dtype="float32"), 1000

        def wait(seconds=None):
            nonlocal now
            if len(sessions) == 2:
                raise Finished
            if seconds is not None:
                self.assertIsNotNone(sessions[0]())
                self.assertEqual(seconds, 300 if now == 10 else 1)
                now += 299 if now == 10 else 1
            else:
                self.assertEqual(now, 310)
                self.assertIsNone(sessions[0]())
                self.assertTrue(audio.sleeping)
                audio.paused = False

        with (
            patch("playback.time.monotonic", lambda: now),
            patch("playback.engine.fast_engine", load),
            patch("playback.engine.fast_speak", generate),
            patch.object(audio._awake, "wait", wait),
        ):
            with self.assertRaises(Finished):
                audio.produce()
        self.assertEqual(len(sessions), 2)
        self.assertEqual([audio.current.audio.get_nowait()[0] for _ in range(2)], [0, 1])

    def test_only_long_silent_gaps_shortened(self):
        signal = np.r_[np.ones(100), np.zeros(200), np.ones(100), np.zeros(600), np.ones(100)]
        result = pace(signal, 1000, 0.24)
        np.testing.assert_array_equal(result[:400], signal[:400])
        self.assertEqual(np.count_nonzero(result), 300)
        self.assertEqual(np.flatnonzero(result)[-1], 779)

    def test_preserve_soft_start_and_tail(self):
        signal = np.array([0.0002, 0.015, 0.8, 0.001, 0.0001], dtype=np.float32)
        result = pace(np.pad(signal, (800, 800)), 1000, 0.28)
        np.testing.assert_array_equal(result[74:79], signal)
        self.assertLess(len(result), 400)

    def test_single_device_and_pause(self):
        audio = Playback([Passage("One."), Passage("Two.")])
        audio.seek(0, "narrator", 1)
        for i in range(2):
            audio.current.audio.put((i, np.full(120, i + 1, dtype="float32"), 1000))
        writes = []

        def consume(block):
            writes.extend(block)
            if len(writes) >= 625:
                audio.paused = len(writes) < 700

        stream = Mock()
        stream.write.side_effect = consume
        factory = Mock(return_value=stream)

        def on_event(event):
            if event == ("end", audio.current, 1):
                raise Finished

        audio.events.put = on_event
        with self.assertRaises(Finished):
            audio.output(factory)
        factory.assert_called_once()
        stream.start.assert_called_once()
        stream.stop.assert_called_once()
        self.assertEqual(writes[:600], [0] * 600)
        self.assertEqual([x for x in writes if x], [1] * 120 + [2] * 120)
        self.assertEqual(len(writes), 600 + 75 + 240)

    def test_seek_discards_old_audio(self):
        audio = Playback([Passage("Skip."), Passage("Play.")])
        audio.seek(0, "narrator", 1)
        stale = audio.current
        stale.audio.put((0, np.ones(100), 1000))
        stream = Mock()
        writes = []

        def consume(block):
            writes.extend(block)
            if len(writes) == 625:
                audio.seek(1, "story", 1)
                audio.current.audio.put((1, np.full(100, 2), 1000))

        stream.write.side_effect = consume
        stream.stop.side_effect = Finished
        with self.assertRaises(Finished):
            audio.output(lambda **kw: stream)
        self.assertEqual(writes[600:], [1] * 25 + [2] * 100)
