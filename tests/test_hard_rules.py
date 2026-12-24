"""Regeln, die ohne Profil blockieren, brauchen eine Begründung in docs/audits/hard-rules.tsv."""

from __future__ import annotations

import unittest

from _support import REPO, ensure_checks_loaded

from ruttla.models import Severity
from ruttla.registry import REGISTRY

AUDIT = REPO / "docs" / "audits" / "hard-rules.tsv"


def read_audit() -> list[list[str]]:
    lines = AUDIT.read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines if line and not line.startswith("#")]


class HardRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        ensure_checks_loaded()

    def test_audit_is_complete_and_well_formed(self) -> None:
        rows = read_audit()
        self.assertTrue(rows)
        self.assertEqual(len({row[0] for row in rows}), len(rows), "doppelte ID")
        for row in rows:
            with self.subTest(rule=row[0]):
                self.assertEqual(len(row), 3)
                self.assertIn(row[0], REGISTRY)
                self.assertIn(row[1], {"hart", "ausnahme", "weich"})
                self.assertTrue(row[2].strip())

    def test_hard_rules_match_the_audit(self) -> None:
        judged = {row[0] for row in read_audit() if row[1] in ("hart", "ausnahme")}
        registered = {c.id for c in REGISTRY.values() if c.safe_by_default}
        self.assertEqual(registered, judged)

    def test_hard_rules_have_error_severity(self) -> None:
        for check in REGISTRY.values():
            if check.safe_by_default:
                with self.subTest(rule=check.id):
                    self.assertEqual(check.default_severity, Severity.ERROR)


if __name__ == "__main__":
    unittest.main()
