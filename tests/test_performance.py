"""Regression guards from the performance baseline (P03-T006/T007).

Finding (2026-09-24): after `strip_comments`, a comment block becomes lines
of spaces. MULTILINE patterns starting with `^\\s*` then (a) backtracked over
the whole whitespace block from every line start — quadratic, 98 s for one
rule on a 69 MB corpus — and (b) could start their match on an earlier blank
line, so the reported line pointed at the top of the comment block instead of
the declaration. `^[ \\t]*` expresses the intent (indentation only).
"""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path

from _support import cli_json, make_tree

from ruttla.checks.python.regex_redos import judged_calls
from ruttla.cli import main
from ruttla.discovery import strip_comments

REPO = Path(__file__).resolve().parents[1]
# 668 literal patterns were judged on 2026-12-25; far fewer means the walk broke.
MIN_JUDGED_PATTERNS = 500


class CommentBlockTests(unittest.TestCase):
    def test_line_number_points_at_declaration_not_comment_block(self) -> None:
        swift = "import SwiftUI\n" + "// note\n" * 30 + "\nclass VM: ObservableObject {}\n"
        with make_tree({"App/VM.swift": swift}) as tmp:
            _, report = cli_json(tmp, "--check", "apple.mainactor_missing_on_observable")
        finding = report["results"][0]["findings"][0]
        self.assertEqual(finding["line"], 33)


class StripCacheTests(unittest.TestCase):
    """Many checks read the same file; its comments are stripped once per run."""

    def test_one_file_is_stripped_once_and_the_cache_ends_with_the_run(self) -> None:
        strip_comments.cache_clear()
        first = strip_comments("a(); // note", ".ts")
        self.assertIs(strip_comments("a(); // note", ".ts"), first)
        with make_tree({"src/app.ts": "const a = 1; // note\n"}) as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                main([str(tmp), "--json"])
        self.assertEqual(strip_comments.cache_info().currsize, 0)


class BacktrackingShapeTests(unittest.TestCase):
    """The budget guard reads patterns instead of timing them: no clock, no load."""

    def test_no_shipped_pattern_has_a_backtracking_shape(self) -> None:
        # Direct call, not a scan: the scan skips files that define rules and probes,
        # which is where nearly every pattern of this repository lives.
        judged, bad = 0, []
        for path in sorted((REPO / "src" / "ruttla").rglob("*.py")):
            for call, line_start, repeat in judged_calls(path.read_text(encoding="utf-8")):
                judged += 1
                if line_start or repeat:
                    bad.append(f"{path.relative_to(REPO).as_posix()}:{call.lineno}")
        self.assertGreater(judged, MIN_JUDGED_PATTERNS)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
