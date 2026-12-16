"""One inference worker, one continuous output stream, bounded prefetch."""

import gc
import threading
import time
from dataclasses import dataclass, field
from queue import Empty, Queue

import engine
from narration import spoken_text

SLEEP_SECONDS = 5 * 60


@dataclass(eq=False)
class Reading:
    start: int
    voice: str
    speed: float
    audio: Queue = field(default_factory=lambda: Queue(2))


def pace(samples, rate, pause, *, preserve_phrasing=False):
    """Keep soft onsets and releases, replacing only excess boundary silence."""
    import numpy as np

    active = np.abs(samples) > 0.0015
    if not active.any():
        raise ValueError("The voice produced no sound.")
    first = active.argmax()
    last = len(active) - active[::-1].argmax()
    head = max(0, first - int(0.075 * rate))
    end = min(len(samples), last + int(0.095 * rate))
    silence = max(0, int(rate * pause) - (end - last) - int(0.075 * rate))

    # Cap unusually long model-generated gaps inside a sentence. Work on
    # 10 ms windows and cut only the quiet center, never speech or breaths.
    step = max(1, rate // 100)
    body = active[first:last]
    voiced = body[: len(body) // step * step].reshape(-1, step).any(axis=1)
    edges = np.flatnonzero(np.diff(np.r_[True, voiced, True])).reshape(-1, 2)
    parts = []
    # A pause after a question can be part of an intentional delivery.
    limit, margin = (90, 30) if preserve_phrasing else (38, 14)
    for start, stop in edges:
        if stop - start > limit:
            parts.append(samples[head : first + (start + margin) * step])
            head = first + (stop - margin) * step
    parts.append(samples[head:end])
    if silence:
        parts.append(np.zeros(silence, dtype=samples.dtype))
    return np.concatenate(parts)


class Playback:
    def __init__(self, lines):
        self.lines = lines
        self.events = Queue()
        self.current = None
        self._paused_at = None
        self._awake = threading.Event()
        self._awake.set()
        self.sleeping = False

    @property
    def paused(self):
        return self._paused_at is not None

    @paused.setter
    def paused(self, value):
        if value and not self.paused:
            self._awake.clear()
            self._paused_at = time.monotonic()
        elif not value:
            self._paused_at = None
            self.sleeping = False
            self._awake.set()

    def idle_seconds(self):
        start = self._paused_at
        return 0 if start is None else time.monotonic() - start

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
        reading = model = loaded = None
        while True:
            if self.paused:
                remaining = SLEEP_SECONDS - self.idle_seconds()
                if remaining > 0:
                    self._awake.wait(remaining)
                else:
                    # Drop the ONNX session even when the prefetch queue is full.
                    # Keep only bounded PCM so resume is sample-accurate.
                    model = loaded = None
                    gc.collect()
                    self.sleeping = self.paused
                    self._awake.wait()
                continue
            if reading is not self.current:
                reading = self.current
                pos = reading.start
            if pos >= len(self.lines) or reading.audio.full():
                time.sleep(0.04)
                continue
            try:
                target = engine.backend(reading.voice)
                if loaded != target:
                    model = None
                    model = engine.load_voice(target)
                    loaded = target
                if reading is not self.current or self.paused:
                    continue
                line = self.lines[pos]
                text = spoken_text(line.text)
                samples, rate = engine.synthesize(model, text, reading.voice, reading.speed)
                samples = pace(
                    samples,
                    rate,
                    line.pause / reading.speed,
                    preserve_phrasing=target == "supertonic",
                )
                reading.audio.put((pos, samples, rate))
                del samples
                pos += 1
            except Exception as exc:
                reading.audio.put((pos, str(exc), None))
                loaded = model = None
                pos = len(self.lines)

    def play(self):
        import sounddevice as sd

        # Prime Bluetooth while ONNX loads, instead of after synthesis.
        rate = engine.sample_rate(self.current.voice)
        self.output(sd.OutputStream, rate)

    def output(self, stream_factory, initial_rate=None):
        import numpy as np

        def open_stream(hz):
            device = stream_factory(samplerate=hz, channels=1, dtype="float32", latency=0.10)
            silence = np.zeros(hz // 40, dtype="float32")
            device.start()
            for _ in range(24):
                device.write(silence)
            return device, silence

        def suspend(device, hz):
            device.stop()
            device.close()
            self._awake.wait()
            return open_stream(hz)

        stream = quiet = None
        rate = initial_rate
        try:
            if rate:
                stream, quiet = open_stream(rate)
            while True:
                reading = self.current
                if stream and self.idle_seconds() >= 5:
                    stream, quiet = suspend(stream, rate)
                    continue
                try:
                    pos, samples, hz = reading.audio.get(timeout=0 if stream else 0.1)
                except Empty:
                    if stream:
                        stream.write(quiet)
                    continue
                if reading is not self.current:
                    continue
                if hz is None:
                    self.paused = True
                    self.events.put(("error", reading, (pos, samples)))
                    continue
                if rate != hz:
                    if stream:
                        stream.close()
                    rate = hz
                    stream, quiet = open_stream(rate)
                self.events.put(("position", reading, pos))
                offset = 0
                while offset < len(samples) and reading is self.current:
                    if self.idle_seconds() >= 5:
                        stream, quiet = suspend(stream, rate)
                    elif self.paused:
                        stream.write(quiet)
                    else:
                        stream.write(samples[offset : offset + len(quiet)])
                        offset += len(quiet)
                del samples
                if reading is self.current:
                    if pos == len(self.lines) - 1:
                        stream.stop()  # drain the output before the UI exits
                        stream.close()
                        stream = rate = None
                    self.events.put(("end", reading, pos))
        finally:
            if stream:
                stream.close()
