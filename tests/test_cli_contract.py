"""CLI-Vertrag (K3): Schalter, Unterbefehle und Exit-Codes sind eingefroren.

Gemessen am echten Parser, nicht am Quelltext: jeder ``ArgumentParser`` legt beim
Aufruf mit ``--help`` seine Aktionen offen. Ein neuer oder entfernter Schalter macht
den Test rot, bis ``tests/golden/cli_contract.json`` bewusst angepasst ist:

    RUTTLA_UPDATE_CLI=1 python3 -m unittest discover -s tests -p test_cli_contract.py

Entfernen oder Umdeuten ist ein Major (ADR-0007), Hinzufügen ein Minor.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import os
import re
import unittest
from unittest import mock

from _support import REPO

from ruttla import cli, engine

GOLDEN = REPO / "tests" / "golden" / "cli_contract.json"


def subcommands() -> list[str]:
    """Unterbefehle aus der Verzweigung in ``main``: Vergleiche ``raw_argv[0] == "…"``."""
    tree = ast.parse((REPO / "src" / "ruttla" / "cli.py").read_text(encoding="utf-8"))
    return sorted({
        node.comparators[0].value for node in ast.walk(tree)
        if isinstance(node, ast.Compare) and ast.unparse(node.left) == "raw_argv[0]"
        and isinstance(node.comparators[0], ast.Constant)
    })


def describe(parser: argparse.ArgumentParser) -> dict:
    options, commands = {}, {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            commands = {name: describe(sub) for name, sub in action.choices.items()}
        elif not isinstance(action, argparse._HelpAction):
            name = "/".join(sorted(action.option_strings)) or action.dest
            options[name] = {
                "nargs": action.nargs,
                "required": action.required,
                "choices": sorted(map(str, action.choices)) if action.choices else None,
            }
    return {"options": options, **({"commands": commands} if commands else {})}


def captured_parser(argv: list[str]) -> argparse.ArgumentParser:
    """Der oberste Parser, den ein Aufruf wirklich benutzt."""
    seen: list[argparse.ArgumentParser] = []
    original = argparse.ArgumentParser.parse_known_args

    def spy(self, *args, **kwargs):
        seen.append(self)
        return original(self, *args, **kwargs)

    with mock.patch.object(argparse.ArgumentParser, "parse_known_args", spy), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.suppress(SystemExit):
        cli.main(argv)
    if not seen:
        raise AssertionError(f"{argv}: kein Parser benutzt")
    return seen[0]


def contract() -> dict:
    return {
        "exit_codes": {name: getattr(engine, name) for name in
                       ("EXIT_OK", "EXIT_FAILED", "EXIT_UNMEASURED", "EXIT_CRASH")},
        "scan": describe(captured_parser(["--help"])),
        "subcommands": {name: describe(captured_parser([name, "--help"]))
                        for name in subcommands()},
    }


class CliContract(unittest.TestCase):
    maxDiff = None

    def test_cli_matches_golden(self) -> None:
        actual = contract()
        self.assertGreaterEqual(len(actual["subcommands"]), 8)
        self.assertTrue(all(c["options"] or c.get("commands")
                            for c in actual["subcommands"].values()))
        if os.environ.get("RUTTLA_UPDATE_CLI") == "1":
            GOLDEN.write_text(json.dumps(actual, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            self.skipTest("Golden neu geschrieben")
        self.assertEqual(actual, json.loads(GOLDEN.read_text(encoding="utf-8")))

    def test_contracts_doc_names_every_flag_and_subcommand(self) -> None:
        row = next(line for line in (REPO / "docs" / "CONTRACTS.md").read_text(encoding="utf-8")
                   .splitlines() if line.startswith("| CLI flags"))
        flag_part, command_part = row.split("Frozen in")[0].split("subcommands")
        documented = set(re.findall(r"--[a-z][\w-]+", flag_part)) | set(re.findall(r"`([a-z]+)`", command_part))
        flags = {opt for name in contract()["scan"]["options"]
                 for opt in name.split("/") if opt.startswith("--")}
        self.assertEqual(documented, flags | set(subcommands()))


if __name__ == "__main__":
    unittest.main()
