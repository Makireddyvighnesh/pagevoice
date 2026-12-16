import unittest
from unittest.mock import patch

import capture
from article import Paragraph, paragraphs
from narration import LIMIT, passages, spoken_text


class ReaderTests(unittest.TestCase):
    def test_selection_with_empty_clipboard(self):
        with (
            patch.object(capture, "win32gui") as gui,
            patch.object(capture, "win32api") as api,
            patch.object(capture, "clip") as clip,
            patch.object(capture, "ctypes") as native,
        ):
            gui.GetForegroundWindow.return_value = 42
            api.GetAsyncKeyState.return_value = 0
            clip.CountClipboardFormats.side_effect = RuntimeError("zero formats")
            native.windll.user32.CountClipboardFormats.return_value = 0
            clip.IsClipboardFormatAvailable.side_effect = [False] * 6 + [True, False]
            clip.GetClipboardSequenceNumber.side_effect = [10, 11]
            clip.GetClipboardData.return_value = "Sample"
            self.assertEqual(capture.capture(False, 42), ("Sample", None))
            clip.EmptyClipboard.assert_called_once()
            clip.CountClipboardFormats.assert_not_called()

    def test_article(self):
        html = b"""<main><h1>News</h1><p class="post-cover-caption">Photo credit</p>
        <nav><li>Navigation</li></nav><article>
        <ul class="toc-list"><li>Contents</li></ul>
        <p>Opening <em>words</em>.<span class="sidenote">Extra</span></p>
        <figure><p>Chart</p><figcaption>Description</figcaption></figure>
        <h2>Next part</h2><aside>Optional</aside><p>Keep this.</p>
        <ul><li>And this.</li></ul><pre>Code</pre>
        <h2>Citation</h2><p>Skip the bibliography.</p></article></main>"""
        self.assertEqual(
            paragraphs(html, "navigation " * 100),
            [
                Paragraph("Opening words."),
                Paragraph("Keep this.", "Next part"),
                Paragraph("And this.", "Next part"),
            ],
        )

    def test_unwrapped_opening_and_nested_list(self):
        html = b"Version:1.0\n<html><article>First words.<p>Body.</p><li>Parent<ul><li>Child</li></ul></li></article></html>"
        self.assertEqual(
            [p.text for p in paragraphs(html, "")], ["First words.", "Body.", "Parent", "Child"]
        )

    def test_no_menu_fallback(self):
        self.assertEqual(paragraphs(b"<nav>Menu</nav>", "Menu"), [])

    def test_math_once(self):
        html = """<p>Error <span class="katex"><math><semantics><mrow><mo>−</mo><mn>0.2</mn></mrow>
        <annotation>-0.2</annotation></semantics></math>
        <span aria-hidden="true">−0.2</span></span>.</p>"""
        self.assertEqual(paragraphs(html.encode(), ""), [Paragraph("Error −0.2.")])

    def test_selection_bypasses_filter(self):
        self.assertEqual(
            paragraphs(None, "Figure 1: the graph", selection=True),
            [Paragraph("Figure 1: the graph")],
        )

    def test_selected_math_echo_is_one_sentence(self):
        for number in ["0.2", "−0.2", "-0.2"]:
            raw = f"Start here. Rounding introduces an error of\r\n{number}\r\n−0.2, which matters. End here."
            lines = list(passages(paragraphs(None, raw, selection=True)))
            self.assertEqual(len(lines), 3)
            self.assertEqual(
                spoken_text(lines[1].text),
                "Rounding introduces an error of minus 0.2, which matters.",
            )

    def test_selection_math_fragment_only(self):
        prefix = b"StartFragment:0000000000\r\nEndFragment:0000000000\r\n<p>Outside</p>"
        body = """<p>Value <span class="katex"><math><semantics><mrow><mo>−</mo><mn>0.2</mn></mrow>
            <annotation>-0.2</annotation></semantics></math>
            <span class="katex-html">−0.2</span></span>.</p>""".encode()
        html = (
            prefix.replace(b"0000000000", b"%010d" % len(prefix), 1).replace(
                b"0000000000", b"%010d" % (len(prefix) + len(body)), 1
            )
            + body
            + b"<p>Outside</p>"
        )
        self.assertEqual(
            paragraphs(html, "Value 0.2−0.2.", selection=True), [Paragraph("Value −0.2.")]
        )

    def test_real_repetition_and_signed_numbers(self):
        self.assertEqual(
            paragraphs(None, "0.2\n−0.2", selection=True), [Paragraph("0.2"), Paragraph("−0.2")]
        )
        text = "Compare 0.2 and −0.2. Repeat 0.2 twice."
        self.assertEqual(paragraphs(None, text, selection=True), [Paragraph(text)])
        lines = paragraphs(None, "Value of\n0.2\n−0.25, respectively.", selection=True)
        self.assertIn("0.2 −0.25", " ".join(p.text for p in lines))

    def test_plain_text(self):
        body = "This long paragraph is the start of the article. " * 4
        self.assertEqual(
            paragraphs(None, "Home\nLogin\nLink\nSubscribe\n" + body), [Paragraph(body.strip())]
        )
        self.assertEqual(paragraphs(b"<div>plain</div>", "plain"), [Paragraph("plain")])

    def test_sentence_pauses(self):
        parts = list(passages([Paragraph("Dr. Jones said “Use 3.2.” Then we rounded.")]))
        self.assertEqual([p.text for p in parts], ["Dr. Jones said “Use 3.2.”", "Then we rounded."])
        self.assertLess(parts[0].pause, parts[1].pause)

    def test_long_text(self):
        text = "word " * 500 + "last."
        parts = [p.text for p in passages([Paragraph(text)])]
        self.assertLessEqual(max(map(len, parts)), LIMIT)
        self.assertEqual(" ".join(parts), text)

    def test_spoken_copy(self):
        self.assertEqual(
            spoken_text("GPUs use NVFP4 at −0.2."), "G P U's use N V F P 4 at minus 0.2."
        )
        self.assertEqual(spoken_text("2^−10 × 4"), "2 to the power of minus 10 times 4.")
        self.assertEqual(
            spoken_text("See https://example.org/path for details."), "See link for details."
        )

    def test_empty(self):
        self.assertEqual(list(passages([Paragraph("...")])), [])
