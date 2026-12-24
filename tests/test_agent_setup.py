"""docs/AGENT_SETUP.md: Kernablauf und Zustimmungsregeln stehen im Prompt.

Der Prompt wird in fremde Projekte kopiert. Ob jeder genannte Befehl und Schalter
in der CLI existiert, prüft test_docs_gate.py.
"""

from __future__ import annotations

import unittest

from _docs import commands
from _support import REPO

DOC = REPO / "docs" / "AGENT_SETUP.md"


class AgentSetupDocTests(unittest.TestCase):
    def setUp(self) -> None:
        self.found = commands(DOC.read_text(encoding="utf-8"))

    def test_core_workflow_is_named(self) -> None:
        joined = {" ".join(t) for t in self.found}
        for needed in (". --format agent", "--self-test --engine required",
                       "rule test .ruttla/packages/NAME", "hub submit NAME --yes",
                       "stats enable", ". --changed-only --format agent"):
            self.assertIn(needed, joined)

    def test_consent_rules_stay_in_the_prompt(self) -> None:
        text = DOC.read_text(encoding="utf-8")
        prompt = text.split("## Prompt", 1)[1].split("## Project snippet", 1)[0]
        block = prompt.split("Never without the user's explicit consent", 1)
        self.assertEqual(len(block), 2, "Zustimmungsabschnitt fehlt im Prompt")
        for command in ("ruttla hub submit NAME --yes", "ruttla stats enable"):
            self.assertIn(command, block[1])


if __name__ == "__main__":
    unittest.main()
