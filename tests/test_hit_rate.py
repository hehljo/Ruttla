"""Trefferquote je Regel: Tabelle in docs/audits/hit-rate.tsv und das Ziehen der Stichprobe."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from _support import REPO, ensure_checks_loaded

from ruttla.models import Severity
from ruttla.registry import REGISTRY

AUDIT = REPO / "docs" / "audits" / "hit-rate.tsv"
MIN_SAMPLE = 5
MIN_RATE = 0.8

_spec = importlib.util.spec_from_file_location("hit_rate", REPO / "scripts" / "hit_rate.py")
hit_rate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hit_rate)


def read_audit() -> list[list[str]]:
    lines = AUDIT.read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines if line and not line.startswith("#")]


def below_threshold(row: list[str]) -> bool:
    """Die letzte Messung zählt: nach der Korrektur, sonst die erste."""
    sample, real = (row[5], row[6]) if row[5] else (row[2], row[3])
    return bool(sample) and int(sample) >= MIN_SAMPLE and (
        not real or int(real) / int(sample) < MIN_RATE)


class HitRateAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        ensure_checks_loaded()

    def test_table_is_well_formed(self) -> None:
        rows = read_audit()
        self.assertGreater(len(rows), 50)
        self.assertEqual(len({row[0] for row in rows}), len(rows), "doppelte ID")
        for row in rows:
            with self.subTest(rule=row[0]):
                self.assertEqual(len(row), 8)
                self.assertIn(row[0], REGISTRY)
                self.assertTrue(row[7].strip())
                for sample, real in ((row[2], row[3]), (row[5], row[6])):
                    if real:
                        self.assertLessEqual(int(real), int(sample))

    def test_rules_below_the_threshold_are_only_hints(self) -> None:
        for row in read_audit():
            if below_threshold(row) and not row[7].startswith(("Ausnahme:", "offen:")):
                with self.subTest(rule=row[0]):
                    self.assertEqual(REGISTRY[row[0]].default_severity, Severity.INFO)

    def test_threshold_uses_the_latest_sample(self) -> None:
        self.assertTrue(below_threshold(["x", "9", "10", "10", "5", "10", "7", "m"]))
        self.assertFalse(below_threshold(["x", "9", "10", "1", "5", "10", "8", "m"]))
        self.assertFalse(below_threshold(["x", "9", "4", "0", "", "", "", "m"]))


class SamplingTests(unittest.TestCase):
    @staticmethod
    def finding(line: int, evidence: str = "") -> dict:
        return {"check": "a.b", "file": "x/f.py", "line": line, "severity": "info",
                "message": "m", "evidence": evidence or f"code {line}"}

    def load(self, rows: list[dict]) -> dict:
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "scan.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            return hit_rate.load(str(path))

    def test_one_loud_repository_cannot_fill_the_sample(self) -> None:
        grouped = self.load([
            {"root": "/loud", "findings": [self.finding(n) for n in range(1, 60)]},
            {"root": "/quiet", "findings": [self.finding(90), self.finding(91)]},
        ])
        roots = [root for root, _ in hit_rate.draw(grouped["a.b"], 6, "s")]
        self.assertEqual(roots.count("/quiet"), 2)
        self.assertEqual(len(roots), 6)

    def test_copies_of_a_line_count_once_and_the_draw_repeats(self) -> None:
        rows = [{"root": root, "findings": [self.finding(1, "same"), self.finding(2)]}
                for root in ("/repo", "/worktree")]
        grouped = self.load(rows)
        self.assertEqual(sum(map(len, grouped["a.b"].values())), 2)
        self.assertEqual(hit_rate.draw(grouped["a.b"], 2, "s"), hit_rate.draw(grouped["a.b"], 2, "s"))

    def test_unscanned_repository_is_not_measured(self) -> None:
        grouped = self.load([{"root": "/broken", "error": "exit 3"}])
        self.assertEqual(dict(grouped), {})


if __name__ == "__main__":
    unittest.main()
