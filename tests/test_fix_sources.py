"""Quellenliste der fix:-Texte: formale Prüfung, offline."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_fix_sources as sources  # noqa: E402

KNOWN = {"web.a"}


class FixSources(unittest.TestCase):
    def test_real_list_is_valid(self):
        rows = sources.read_rows(sources.LISTE.read_text(encoding="utf-8"))
        known = set(sources.IDS.read_text(encoding="utf-8").split())
        self.assertEqual(sources.offline_errors(rows, known), [])

    def test_broken_rows_are_reported(self):
        good = ["web.a", "x", "x", "https://example.org/"]
        self.assertEqual(sources.offline_errors([good], KNOWN), [])
        for rows in ([], [good[:3]], [["web.b", *good[1:]]],
                     [[*good[:3], "http://example.org/"]], [["web.a", "", "x", good[3]]]):
            with self.subTest(rows=rows):
                self.assertEqual(len(sources.offline_errors(rows, KNOWN)), 1)

    def test_terms_are_searched_in_visible_text(self):
        page = sources.page_text("<script>foo()</script><p>a&amp;b <code>bar</code>()</p>", False)
        self.assertEqual(sources.missing_terms(page, "a&b ; bar()"), [])
        self.assertEqual(sources.missing_terms(page, "foo()"), ["foo()"])


if __name__ == "__main__":
    unittest.main()
