"""One inference worker, one continuous output stream, bounded prefetch."""

import threading
import time
from dataclasses import dataclass, field
from queue import Empty, Queue

import engine
from narration import spoken_text


@dataclass(eq=False)
class Reading:
    start: int
    voice: str
    speed: float
    audio: Queue = field(default_factory=lambda: Queue(2))


def pace(samples, rate, pause):
    """Keep soft onsets and releases, replacing only excess boundary silence."""
    import numpy as np

    active = np.flatnonzero(np.abs(samples) > 0.0003)
    if not len(active):
        raise ValueError("The voice produced no sound.")
    head = max(0, active[0] - int(0.075 * rate))
    end = min(len(samples), active[-1] + int(0.095 * rate) + 1)
    silence = max(0, int(rate * pause) - (end - active[-1]) - int(0.075 * rate))
    return np.pad(samples[head:end], (0, silence))


class Playback:
    def __init__(self, lines):
        self.lines = lines
        self.events = Queue()
        self.current = None
        self.paused = False

    def seek(self, start, voice, speed):
        # Changing the reference also discards buffered passages from older seeks.
        self.current = Reading(start, voice, speed)

    def start(self):
        for worker in (self.produce, self.play):
            threading.Thread(target=self.guard, args=(worker,), daemon=True).start()

    def guard(self, work):
        try:
            work()
        except Exception as exc:
            self.events.put(("fatal", None, str(exc)))

    def produce(self):
        reading = model = fast = None
        while True:
            if reading is not self.current:
                reading = self.current
                pos = reading.start
            if pos >= len(self.lines) or reading.audio.full():
                time.sleep(0.04)
                continue
            try:
                if fast != (reading.voice == "fast"):
                    model = None
                    fast = reading.voice == "fast"
                    model = engine.fast_engine() if fast else engine.load_engine()
                if reading is not self.current:
                    continue
                line = self.lines[pos]
                text = spoken_text(line.text)
                if fast:
                    samples, rate = engine.fast_speak(model, text, reading.speed)
                else:
                    samples, rate = engine.speak(model, text, reading.voice, reading.speed)
                reading.audio.put((pos, pace(samples, rate, line.pause), rate))
                pos += 1
            except Exception as exc:
                reading.audio.put((pos, str(exc), None))
                fast = None
                pos = len(self.lines)

    def play(self):
        import sounddevice as sd

        self.output(sd.OutputStream)

    def output(self, stream_factory):
        import numpy as np

        stream = rate = quiet = None
        try:
            while True:
                reading = self.current
                try:
                    pos, samples, hz = reading.audio.get(timeout=0 if stream else 0.1)
                except Empty:
                    if stream:
                        stream.write(quiet)
                    continue
                if reading is not self.current:
                    continue
                if hz is None:
                    self.events.put(("error", reading, (pos, samples)))
                    continue
                if rate != hz:
                    if stream:
                        stream.close()
                    rate = hz
                    quiet = np.zeros(rate // 40, dtype="float32")
                    stream = stream_factory(
                        samplerate=rate, channels=1, dtype="float32", latency=0.10
                    )
                    stream.start()
                    # Let Bluetooth sinks wake before sending any speech.
                    for _ in range(24):
                        stream.write(quiet)
                self.events.put(("position", reading, pos))
                offset = 0
                while offset < len(samples) and reading is self.current:
                    if self.paused:
                        stream.write(quiet)
                    else:
                        stream.write(samples[offset : offset + len(quiet)])
                        offset += len(quiet)
                if reading is self.current:
                    if pos == len(self.lines) - 1:
                        stream.stop()  # drain the output before the UI exits
                        stream.close()
                        stream = rate = None
                    self.events.put(("end", reading, pos))
        finally:
            if stream:
                stream.close()
