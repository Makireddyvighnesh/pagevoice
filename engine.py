from pathlib import Path

MODELS = Path(__file__).resolve().parent / "models"
BLENDS = {
    "narrator": {"af_heart": 0.45, "af_bella": 0.35, "af_nicole": 0.20},
    "story": {"am_michael": 0.55, "am_fenrir": 0.35, "am_onyx": 0.10},
}
VOICES = {
    "Narrator  /  US": "narrator",
    "Story  /  US": "story",
    "Heart  /  US": "af_heart",
    "Bella  /  US": "af_bella",
    "Michael  /  US": "am_michael",
    "Emma  /  UK": "bf_emma",
    "George  /  UK": "bm_george",
}


def load_engine(threads=3):
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(
        str(MODELS / "kokoro.onnx"), options, providers=["CPUExecutionProvider"]
    )
    return Kokoro.from_session(session, str(MODELS / "voices.bin"))


def speak(engine, text, voice, speed):
    # Preserve quiet consonants. Playback adds device warm-up and manages gaps.
    style = voice
    if voice in BLENDS:
        style = sum(engine.get_voice_style(name) * weight for name, weight in BLENDS[voice].items())
    return engine.create(
        text,
        voice=style,
        speed=speed,
        trim=False,
        lang="en-gb" if voice.startswith("b") else "en-us",
    )


def fast_engine():
    import json

    import onnxruntime as ort
    from piper_tts import PiperVoice
    from piper_tts.config import PiperConfig

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(
        str(MODELS / "lessac.onnx"), options, providers=["CPUExecutionProvider"]
    )
    config = json.loads((MODELS / "lessac.onnx.json").read_text(encoding="utf8"))
    return PiperVoice(session, PiperConfig.from_dict(config))


def fast_speak(engine, text, speed):
    import numpy as np
    from piper_tts import SynthesisConfig

    config = SynthesisConfig(length_scale=1 / speed)
    rate = engine.config.sample_rate
    parts = []
    for sentence in engine.synthesize(text, config):
        parts.extend([sentence.audio_float_array, np.zeros(int(rate * 0.19), dtype="float32")])
    return np.concatenate(parts) if parts else np.zeros(100, dtype="float32"), rate


if __name__ == "__main__":
    import time

    import soundfile

    for n in (3, 2, 4, 1):
        start = time.perf_counter()
        engine = load_engine(n)
        print(n, "load", time.perf_counter() - start, engine._input_dtypes)
        for voice in VOICES.values():
            start = time.perf_counter()
            audio, rate = speak(
                engine,
                "Learning a new idea takes time. Let's slow down and walk through one example, step by step.",
                voice,
                1.0,
            )
            print(voice, round(len(audio) / rate, 2), round(time.perf_counter() - start, 2))
            if n == 3:
                soundfile.write(voice + ".wav", audio, rate)
