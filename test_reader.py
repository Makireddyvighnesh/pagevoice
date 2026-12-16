import unittest
from unittest.mock import patch

import capture

from capture import article, chunks


class ReaderTests(unittest.TestCase):
    def test_selection_with_empty_clipboard(self):
        with (patch.object(capture, "win32gui") as gui,
              patch.object(capture, "win32api") as api,
              patch.object(capture, "clip") as clip,
              patch.object(capture, "ctypes") as native):
            gui.GetForegroundWindow.return_value = 42
            api.GetAsyncKeyState.return_value = 0
            clip.CountClipboardFormats.side_effect = RuntimeError("zero formats")
            native.windll.user32.CountClipboardFormats.return_value = 0
            clip.IsClipboardFormatAvailable.side_effect = [False] * 6 + [True]
            clip.GetClipboardSequenceNumber.side_effect = [10, 11]
            clip.GetClipboardData.return_value = "Sample"
            self.assertEqual(capture.capture(False, 42), "Sample")
            clip.EmptyClipboard.assert_called_once()
            clip.CountClipboardFormats.assert_not_called()

    def test_article(self):
        paragraph = "Short sentences make it easier to follow an explanation. " * 3
        html = f"<nav>Menu</nav><main><h1>Reading</h1><p>{paragraph}</p><aside>Ad</aside></main>"
        self.assertEqual(article(html.encode(), paragraph), "Reading\n" + paragraph.strip())

    def test_fallback(self):
        self.assertEqual(article(b"<div>plain</div>", "plain"), "plain")

    def test_long_text(self):
        text = "word " * 500 + "last."
        parts = list(chunks(text))
        self.assertLessEqual(max(map(len, parts)), 185)
        self.assertEqual(" ".join(parts), text)

    def test_urls(self):
        self.assertEqual(list(chunks("See https://example.org/path for details.")),
                         ["See link for details."])

    def test_empty(self):
        self.assertEqual(list(chunks("   \n ...")), [])


if __name__ == "__main__":
    unittest.main()
