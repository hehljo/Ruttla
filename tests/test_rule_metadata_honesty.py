"""Abweichende Befundschweren sind erklärt (R4-4), Schwellen haben einen Namen (R4-5)."""

from __future__ import annotations

import ast
import inspect
import tempfile
import unittest
from pathlib import Path

from _support import REPO, ensure_checks_loaded

from ruttla.catalog import explain, rules_markdown
from ruttla.config import Config
from ruttla.core import Context
from ruttla.models import Severity
from ruttla.registry import REGISTRY, Check
from ruttla.selftest import _materialise

CHECKS = REPO / "src" / "ruttla" / "checks"


def severities_in_probes(check: Check) -> set[Severity]:
    found = set()
    for case in check.self_tests:
        with tempfile.TemporaryDirectory() as work:
            _materialise(work, case.files)
            found |= {f.severity for f in check.fn(Context(root=work, config=Config())).findings}
    return found


def severities_in_source(check: Check) -> set[Severity]:
    """Auch Zweige ohne Probe: jedes Severity.X im Rumpf der Check-Funktion."""
    tree = ast.parse(inspect.getsource(check.fn))
    return {
        Severity[node.attr]
        for stmt in tree.body[0].body for node in ast.walk(stmt)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
        and node.value.id == "Severity"
    }


def unnamed_thresholds(source: str) -> list[int]:
    """Zeilen, in denen ein Vergleich eine getippte Zahl ab 8 enthält.

    Darunter liegen Zählungen und Indizes (len(x) < 2). Suchfenster in Zeichen
    oder Zeilen sind keine Vergleiche und keine Schwellen eines Urteils.
    """
    return [
        node.lineno
        for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Compare)
        for part in (node.left, *node.comparators)
        if isinstance(part, ast.Constant) and type(part.value) in (int, float)
        and abs(part.value) >= 8
    ]


class SeverityNotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        ensure_checks_loaded()

    def test_deviating_severity_is_explained(self) -> None:
        for check in REGISTRY.values():
            if check.engine:
                continue  # Die Engine vergibt nur die Regelschwere.
            with self.subTest(rule=check.id):
                others = (severities_in_probes(check) | severities_in_source(check)) - {check.default_severity}
                self.assertEqual(bool(others), bool(check.severity_note), sorted(s.value for s in others))
                for severity in others:
                    self.assertIn(f"`{severity.value}`", check.severity_note)

    def test_note_is_shown(self) -> None:
        note = REGISTRY["apple.project_settings"].severity_note
        self.assertIn(note, explain("apple.project_settings"))
        self.assertIn(note, rules_markdown())
        self.assertNotIn("other severities", explain("apple.system_font_relative_to"))


class NamedThresholds(unittest.TestCase):
    def test_checks_compare_against_named_constants(self) -> None:
        files = sorted(CHECKS.rglob("*.py"))
        self.assertTrue(files)
        hits = [f"{Path(p).relative_to(REPO)}:{line}" for p in files
                for line in unnamed_thresholds(p.read_text(encoding="utf-8"))]
        self.assertEqual(hits, [])

    def test_scanner_sees_both_directions(self) -> None:
        self.assertEqual(unnamed_thresholds("if x < 1600:\n    pass\n"), [1])
        self.assertEqual(unnamed_thresholds("if x < _MIN or len(y) < 2:\n    pass\n"), [])


if __name__ == "__main__":
    unittest.main()
