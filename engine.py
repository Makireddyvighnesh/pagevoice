from pathlib import Path

import supertonic

MODELS = Path(__file__).resolve().parent / "models"
PIPER_MODELS = {"fast": "lessac", "amy": "amy"}
BLENDS = {
    "narrator": {"af_heart": 0.45, "af_bella": 0.35, "af_nicole": 0.20},
    "story": {"am_michael": 0.55, "am_fenrir": 0.35, "am_onyx": 0.10},
}
VOICES = {
    "F5  /  British": "super_f5",
    "F1  /  American": "super_f1",
    "M2  /  American": "super_m2",
    "Amy  /  US": "amy",
    "Narrator  /  US": "narrator",
    "Story  /  US": "story",
    "Heart  /  US": "af_heart",
    "Bella  /  US": "af_bella",
    "Michael  /  US": "am_michael",
    "Emma  /  UK": "bf_emma",
    "George  /  UK": "bm_george",
    "Lessac  /  Fast US": "fast",
}


def backend(voice):
    if voice in supertonic.STYLES:
        return "supertonic"
    return PIPER_MODELS.get(voice, "kokoro")


def sample_rate(voice):
    if voice in supertonic.STYLES:
        return supertonic.RATE
    return 22050 if voice in PIPER_MODELS else 24000


def load_voice(target):
    if target == "supertonic":
        return supertonic.Supertonic(session)
    return load_engine() if target == "kokoro" else fast_engine(target)


def synthesize(model, text, voice, speed):
    if voice in supertonic.STYLES:
        return model.speak(text, voice, speed)
    if voice in PIPER_MODELS:
        return fast_speak(model, text, speed)
    return speak(model, text, voice, speed)


def session(filename, threads):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    # Sentence lengths vary. Don't hold on to the largest activation buffers.
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(str(MODELS / filename), options, providers=["CPUExecutionProvider"])


def load_engine(threads=3):
    from kokoro_onnx import Kokoro

    return Kokoro.from_session(session("kokoro.onnx", threads), str(MODELS / "voices.bin"))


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


def fast_engine(name="lessac"):
    import json

    from piper_tts import PiperVoice
    from piper_tts.config import PiperConfig

    config = json.loads((MODELS / f"{name}.onnx.json").read_text(encoding="utf8"))
    return PiperVoice(session(f"{name}.onnx", 3), PiperConfig.from_dict(config))


def fast_speak(engine, text, speed):
    import numpy as np
    from piper_tts import SynthesisConfig

    config = SynthesisConfig(length_scale=1 / speed, noise_scale=0.52, noise_w_scale=0.36)
    rate = engine.config.sample_rate
    parts = []
    for sentence in engine.synthesize(text, config):
        parts.append(sentence.audio_float_array)
    if not parts:
        raise ValueError("This passage contains no pronounceable words.")
    return (parts[0] if len(parts) == 1 else np.concatenate(parts)), rate


if __name__ == "__main__":
    import time

    import soundfile

    for n in (3, 2, 4, 1):
        start = time.perf_counter()
        engine = load_engine(n)
        print(n, "load", time.perf_counter() - start, engine._input_dtypes)
        for voice in VOICES.values():
            if backend(voice) != "kokoro":
                continue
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
