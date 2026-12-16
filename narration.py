"""Keep the transcript as written. Expand notation only in the spoken copy."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Passage:
    text: str
    section: str = ""
    paragraph_end: bool = True

    @property
    def pause(self):
        if self.paragraph_end:
            return 0.38
        return 0.24 if self.text.rstrip("”’\"')").endswith((".", "!", "?")) else 0.10


BOUNDARY = re.compile(r"""(?<=[.!?])["'”’)]*\s+""")
ABBREV = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|vs|e\.g|i\.e|Fig|Eq|St|No|[A-Z])\.$")
LIMIT = 255


def sentences(text):
    start = 0
    for match in BOUNDARY.finditer(text):
        if ABBREV.search(text[start : match.start()]):
            continue
        yield text[start : match.end()].strip()
        start = match.end()
    if start < len(text):
        yield text[start:]


def split_long(text):
    while len(text) > LIMIT:
        points = [
            m.start()
            for m in re.finditer(
                r"(?<=[,;:—]) | (?=and |but |which |because |while )", text[: LIMIT + 1]
            )
            if m.start() > LIMIT // 3
        ]
        cut = points[-1] if points else text.rfind(" ", 0, LIMIT + 1)
        if cut <= 0:
            cut = LIMIT
        yield text[:cut]
        text = text[cut:].lstrip()
    if text:
        yield text


def passages(paragraphs):
    for paragraph in paragraphs:
        parts = [
            part
            for sentence in sentences(paragraph.text)
            for part in split_long(sentence)
            if re.search(r"[a-zA-Z0-9]", part)
        ]
        for i, part in enumerate(parts):
            yield Passage(part, paragraph.section, i == len(parts) - 1)


def group_phrases(lines):
    """Let the voice hear a short sentence and its follow-up in the same call."""
    pending = None
    for line in lines:
        if pending is not None:
            joined = pending.text + " " + line.text
            if (
                pending.section == line.section
                and not pending.paragraph_end
                and len(joined) <= 160
                and len(pending.text) <= 95
            ):
                pending = Passage(joined, line.section, line.paragraph_end)
                continue
            yield pending
        pending = line
    if pending is not None:
        yield pending


def spoken_text(text):
    text = re.sub(
        r"https?://[^\s]+", lambda m: "link" + (m[0][-1] if m[0][-1] in ".!?,;" else ""), text
    )
    text = text.translate(
        str.maketrans(
            {
                "−": "-",
                "‑": "-",
                "’": "'",
                "×": " times ",
                "÷": " divided by ",
                "⋅": " times ",
                "±": " plus or minus ",
                "≈": " approximately ",
                "=": " equals ",
                "≤": " at most ",
                "≥": " at least ",
                "→": " to ",
            }
        )
    )
    text = re.sub(
        r"\b(?:e\.g\.|i\.e\.),?", lambda m: "for example," if m[0][0] == "e" else "that is,", text
    )
    text = re.sub(
        r"\b(GPU|CPU|LLM|API|TPU|SSD|RNN|CNN|MLP|RHT|AI)(s?)\b",
        lambda m: " ".join(m[1]) + ("'s" if m[2] else ""),
        text,
    )
    text = re.sub(
        r"\b(NVFP|MXFP|BF|FP|INT|GB|H)(\d+)(s?)\b",
        lambda m: " ".join(m[1]) + " " + m[2] + ("'s" if m[3] else ""),
        text,
    )
    text = re.sub(r"\bMoE\b", "mixture of experts", text)
    text = re.sub(r"(?<=\d)x\b", " times", text)
    text = re.sub(r"(?<=\d)-bit\b", " bit", text)
    text = re.sub(r"(?<=\d)%", " percent", text)
    text = re.sub(r"(?<=\d)/(?=\d)", " divided by ", text)
    text = re.sub(r"\^T\b", " transpose", text)
    text = text.replace("^", " to the power of ").replace("_", " sub ")
    text = re.sub(r"(?<!\w)-(?=\d)", "minus ", text)
    text = " ".join(text.split())
    if text and text[-1] not in '.?!:;,”"':
        text += "."
    return text
