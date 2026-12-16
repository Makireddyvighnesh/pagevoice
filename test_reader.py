import unittest

from capture import article, chunks


class ReaderTests(unittest.TestCase):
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
