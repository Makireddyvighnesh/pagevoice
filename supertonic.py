"""English, single-speaker Supertonic 3 inference on the quantized ONNX export."""

import re
import unicodedata
from pathlib import Path
from textwrap import wrap

ROOT = Path(__file__).resolve().parent / "models" / "supertonic"
RATE = 44100
STYLES = {"super_f5": 4, "super_f1": 0, "super_m2": 6}
DIGITS = "zero one two three four five six seven eight nine".split()
# One latent frame represents six 512-sample chunks in this model.
FRAME_SAMPLES = 6 * 512


def prepare(text):
    """Use written-out decimal digits so the decimal point isn't a sentence break."""

    def decimal(match):
        whole, fraction = match.groups()
        integer = DIGITS[int(whole)] if len(whole) == 1 else whole
        return integer + " point " + " ".join(DIGITS[int(n)] for n in fraction)

    text = re.sub(r"(?<![\w.])([0-9]+)\.([0-9]+)(?!\w|\.\d)", decimal, text)
    text = text.translate(
        str.maketrans(
            {"—": ", ", "–": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "&": " and ", "@": " at "}
        )
    )
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"\s+([,.!?;:])", r"\1", " ".join(text.split()))


class Supertonic:
    def __init__(self, session):
        import numpy as np

        # This export stores two banks of speaker styles and a six-int64 header.
        path = ROOT / "voice.bin"
        if not path.is_file():
            raise FileNotFoundError("Run install.ps1 to install Supertonic, or select Amy.")
        if np.fromfile(path, "<i8", count=6).tolist() != [10, 50, 256, 10, 8, 16]:
            raise ValueError("Unexpected Supertonic voice bank. Run install.ps1 to repair it.")
        bank = np.fromfile(path, "<f4", offset=48)
        self.styles = bank[:128000].reshape(10, 50, 256)
        self.timing = bank[128000:].reshape(10, 8, 16)
        self.alphabet = np.fromfile(ROOT / "unicode_indexer.bin", "<i4")
        self.duration, self.encoder, self.flow, self.vocoder = [
            session(f"supertonic/{name}.int8.onnx", 3)
            for name in ("duration_predictor", "text_encoder", "vector_estimator", "vocoder")
        ]
        self.rng = np.random.default_rng(42)

    def speak(self, text, voice, speed, steps=5):
        import numpy as np

        # Number expansion can push a short-looking formula over the model's
        # recommended English input length. Bound the activation buffers too.
        parts = wrap(prepare(text), width=285, break_on_hyphens=False)
        if not parts:
            raise ValueError("This passage contains no pronounceable words.")
        audio = [self._render(part, STYLES[voice], speed, steps) for part in parts]
        return (audio[0] if len(audio) == 1 else np.concatenate(audio)), RATE

    def _render(self, text, sid, speed, steps):
        import numpy as np

        codes = [
            self.alphabet[ord(c)] if ord(c) < len(self.alphabet) else -1 for c in f"<en>{text}</en>"
        ]
        ids = np.array([[v if v >= 0 else self.alphabet[32] for v in codes]], dtype=np.int64)
        mask = np.ones((1, 1, len(codes)), np.float32)
        common = {"text_ids": ids, "text_mask": mask}
        style = self.styles[sid : sid + 1]
        duration = self.duration.run(None, dict(common, style_dp=self.timing[sid : sid + 1]))[
            0
        ].item()
        count = int(RATE * duration / (1.08 * speed))
        if not 0 < count <= 45 * RATE:
            raise ValueError("Unable to estimate this passage's duration.")
        encoded = self.encoder.run(None, dict(common, style_ttl=style))[0]
        frames = (count + FRAME_SAMPLES - 1) // FRAME_SAMPLES
        latent = self.rng.standard_normal((1, 144, frames), dtype=np.float32)
        inputs = dict(
            text_emb=encoded,
            style_ttl=style,
            text_mask=mask,
            latent_mask=np.ones((1, 1, frames), np.float32),
            total_step=np.array([steps], np.float32),
        )
        for i in range(steps):
            inputs["noisy_latent"] = latent
            inputs["current_step"] = np.array([i], np.float32)
            latent = self.flow.run(None, inputs)[0]
        samples = self.vocoder.run(None, {"latent": latent})[0].reshape(-1)[:count]
        return samples
