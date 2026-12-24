"""Doku-Gate (R5-3, K6): README (en/de), CONTRACTS und AGENT_SETUP gegen den Code.

Geprüft werden Befehle, Schalter samt festen Werten (Formate), Exit-Codes mit
Bedeutung, Dateinamen, Links und Formatnamen. Die Prüfer stehen in `_docs.py`.
"""

from __future__ import annotations

import re
import unittest

import _docs
from _support import REPO

from ruttla.models import SCHEMA_VERSION

# Datei → Mindestzahl gefundener Befehle, Einzelschalter und Dateiverweise.
# Null gefundene Stellen wären trivial grün; die Zahlen liegen knapp unter dem Stand 24.12.2026.
DOCS = {
    "README.md": (34, 6, 36),
    "README.de.md": (30, 7, 34),
    "docs/CONTRACTS.md": (5, 20, 24),
    "docs/AGENT_SETUP.md": (24, 4, 5),
}


def read(name: str) -> str:
    return (REPO / name).read_text(encoding="utf-8")


def findings(name: str, text: str) -> list[str]:
    return (_docs.command_findings(text) + _docs.flag_findings(text)
            + _docs.exit_findings(text) + _docs.file_findings(text, (REPO / name).parent))


class DocsGate(unittest.TestCase):
    maxDiff = None

    def test_docs_match_the_code(self) -> None:
        for name in DOCS:
            with self.subTest(doc=name):
                self.assertEqual(findings(name, read(name)), [])

    def test_enough_was_measured(self) -> None:
        for name, minimum in DOCS.items():
            text = read(name)
            links, paths = _docs.file_references(text)
            counted = (len(_docs.commands(text)), len(_docs.loose_flags(text)), len(links) + len(paths))
            with self.subTest(doc=name, counted=counted):
                self.assertTrue(all(c >= m for c, m in zip(counted, minimum, strict=True)), counted)

    def test_contracts_name_every_format_and_the_schema_version(self) -> None:
        text = read("docs/CONTRACTS.md")
        documented = re.search(r"`--format ([a-z|]+)`", text).group(1).split("|")
        self.assertEqual(sorted(documented), _docs.contract()["scan"]["options"]["--format"]["choices"])
        self.assertIn(f"`schema_version` {SCHEMA_VERSION};", text)

    def test_invented_statements_turn_every_doc_red(self) -> None:
        """Gegenprobe: genau der eine eingebaute Fehler wird gemeldet."""
        cases = {
            "Schalter im Befehl": ("`ruttla . --turbo`", "--turbo"),
            "Schalter im Codeblock": ("```bash\nruttla . --turbo   # schnell\n```", "--turbo"),
            "Schalter allein": ("Mit `--turbo` geht es schneller.", "--turbo"),
            "Schalter ohne Codeformat": ("Mit --turbo geht es schneller.", "--turbo"),
            "Schalter über Zeilenumbruch": ("`ruttla .\n--turbo`", "--turbo"),
            "Schalter am falschen Befehl": ("`ruttla guard . --strict`", "--strict"),
            "Engine-Schalter": ("`ruttla-engine selftest --turbo`", "--turbo"),
            "Checkout-Aufruf": ("`python3 master_gate.py . --turbo`", "--turbo"),
            "Format": ("`ruttla . --format yaml`", "yaml"),
            "Format in Alternative": ("`ruttla --list [--format json|yaml]`", "yaml"),
            "Format allein": ("`--format yaml`", "yaml"),
            "Unterbefehl": ("`ruttla publish`", "publish"),
            "Unterbefehl in Alternative": ("`ruttla hub search|publish`", "publish"),
            "Kurzform": ("`stats upload`", "upload"),
            "Exit-Code": ("Das endet mit Exit 4.", "4"),
            "Bedeutung": ("| 2 | alles bestanden |", "alles bestanden"),
            "Link": ("[x](docs/NOPE.md)", "NOPE.md"),
            "Repo-Datei": ("`docs/NOPE.md`", "NOPE.md"),
            "Repo-Datei im Codeblock": ("```bash\npython3 scripts/nope.py\n```", "nope.py"),
            "Projektdatei": ("`.ruttla/ausnahmen.toml`", "ausnahmen.toml"),
            "Formatname": ("`ruttla-rule/9`", "ruttla-rule/9"),
        }
        for name in DOCS:
            text = read(name)
            for label, (sabotage, expected) in cases.items():
                with self.subTest(doc=name, case=label):
                    found = findings(name, f"{text}\n\n{sabotage}\n")
                    self.assertTrue(found and all(expected in f for f in found), found)

    def test_removed_exit_code_is_red(self) -> None:
        text = "| 0 | clean |\n| 1 | blocking finding |\n| 3 | runner error |\n"
        self.assertEqual(_docs.exit_findings(text), ["Exit-Code 2 ist nicht erklärt"])
        self.assertEqual(_docs.exit_findings(text + "| 2 | nothing measured |\n"), [])

    def test_anchor_is_followed(self) -> None:
        good = "[x](RULE_FORMAT.md#hub-packages-ruttla-hub-p10-t010)"
        self.assertEqual(_docs.file_findings(good, REPO / "docs"), [])
        self.assertTrue(_docs.file_findings("[x](RULE_FORMAT.md#nope)", REPO / "docs"))

    def test_foreign_tools_are_not_judged(self) -> None:
        self.assertEqual(_docs.flag_findings("`git ls-files --cached` · `cargo build --release`"), [])


if __name__ == "__main__":
    unittest.main()
