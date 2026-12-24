"""Difference gate over the public corpus (R3-4): a deviating rule turns it red."""

from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _support import REPO, ensure_checks_loaded, require_engine

_spec = importlib.util.spec_from_file_location("diff_corpus", REPO / "scripts" / "diff_corpus.py")
diff_corpus = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(diff_corpus)

from ruttla.declarative import rules_dir  # noqa: E402

RULE = "docs.trailing_whitespace"


class CorpusGate(unittest.TestCase):
    def setUp(self) -> None:
        self.binary = require_engine(self)
        ensure_checks_loaded()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(os.path.realpath(self._tmp.name))
        env = mock.patch.dict(os.environ, RUTTLA_ENGINE_BIN=str(self.binary))
        env.start()
        self.addCleanup(env.stop)
        self.golden = json.loads(diff_corpus.GOLDEN.read_text(encoding="utf-8"))

    def test_corpus_matches_the_frozen_state(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = diff_corpus.run(self.tmp, self.binary, write=False)
        self.assertEqual(code, diff_corpus.EXIT_OK, out.getvalue())

    def test_deviating_rule_turns_the_whole_run_red(self) -> None:
        rules = self.tmp / "regeln"
        shutil.copytree(rules_dir(), rules)
        path = next(rules.rglob(f"{RULE}.toml"))
        text = path.read_text(encoding="utf-8")
        changed = text.replace('severity = "warning"', 'severity = "error"')
        self.assertNotEqual(changed, text)
        path.write_text(changed, encoding="utf-8", newline="\n")
        out = io.StringIO()
        with mock.patch.object(diff_corpus.declarative, "rules_dir", lambda: rules), \
                contextlib.redirect_stdout(out):
            code = diff_corpus.run(self.tmp / "lauf", self.binary, write=False)
        self.assertEqual(code, diff_corpus.EXIT_DIFF)
        lines = [ln for ln in out.getvalue().splitlines() if ln.startswith("✗")]
        self.assertTrue(lines)
        self.assertTrue(all(RULE in ln for ln in lines), lines)

    def test_missing_extra_and_changed_entries_are_reported(self) -> None:
        want = self.golden["findings"]
        self.assertEqual(diff_corpus.compare_frozen("f", want, copy.deepcopy(want)), [])
        less = {k: v for k, v in want.items() if k != RULE}
        self.assertIn("nicht gemessen", diff_corpus.compare_frozen("f", want, less)[0])
        self.assertIn("fehlt im Soll-Stand", diff_corpus.compare_frozen("f", less, want)[0])

    def test_detection_difference_is_red(self) -> None:
        real = diff_corpus.engine_diff.engine_detect

        def lying(*args, **kwargs):
            return {**real(*args, **kwargs), "platforms": ["cobol"]}

        trees = {"case": diff_corpus.write_tree(self.tmp / "t", {"a.py": "x = 1\n"})}
        self.assertEqual(diff_corpus.compare_trees(self.binary, trees)[1], [])
        with mock.patch.object(diff_corpus.engine_diff, "engine_detect", lying):
            self.assertTrue(diff_corpus.compare_trees(self.binary, trees)[1])

    def test_mixed_projects_are_recognised(self) -> None:
        expected = {"godot_ios_export": {"godot", "apple"},
                    "godot_unreal_unity": {"godot", "unreal", "unity"},
                    "swift_python_tools": {"apple", "python"},
                    "web_supabase": {"web"},
                    "python_raspberry": {"python", "raspberry"}}
        for name, platforms in expected.items():
            with self.subTest(case=name):
                found = self.golden["detect"][f"cases/{name}"]["platforms"]
                self.assertLessEqual(platforms, set(found))


if __name__ == "__main__":
    unittest.main()
