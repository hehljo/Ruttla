"""Report-Vertrag (K3): JSON, Agent-Format und SARIF eines echten Laufs sind eingefroren.

Eine Projektmappe löst jede Feldgruppe aus; die drei Ausgaben stehen unter
``tests/golden/``. Ändert sich eine Ausgabe bewusst:

    RUTTLA_UPDATE_REPORTS=1 python3 -m unittest discover -s tests -p test_report_contract.py

Felder entfernen oder umdeuten ist ein Major (ADR-0007), Anhängen ein Minor.
"""

from __future__ import annotations

import contextlib
import copy
import datetime as dt
import io
import json
import os
import re
import unittest

from _support import REPO, cli, make_tree

from ruttla import __version__
from ruttla.reporting.agent import print_agent

try:  # optional dev dependency
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None

GOLDEN = REPO / "tests" / "golden"
SCHEMA = json.loads((REPO / "schemas" / "report.schema.json").read_text(encoding="utf-8"))
FILES = {"json": "json_report.json", "agent": "report_agent.txt", "sarif": "sarif_report.json"}
RUNNER_STATE = "report_runner_state.json"

SHELL = "```bash\n./app --join=<HOST_IP>\n```\n"
CHECKS = ("docs.unquoted_shell_placeholder", "web.grid_fr_without_minmax",
          "python.regex_quadratic_line_start")
EXPIRED = ('schema = "ruttla-baseline/1"\n[[accepted]]\nfingerprint = "0"\n'
           'check = "web.grid_fr_without_minmax"\nfile = "grid.css"\ncount = 1\n'
           'reason = "Altlast"\nadded = 2020-01-01\nexpires = 2020-06-01\n')
TREE = {
    "README.md": "# Demo\n\n" + SHELL + "\n" + SHELL,     # blockierend, einer davon gekürzt
    "grid.css": ".a { grid-template-columns: 1fr 1fr; }\n",   # beratend
    "big.py": "x = 1\n" * 100,                            # übersprungen, daher nicht gemessen
    ".ruttla.toml": "config_version = 1\n[gate]\nmax_file_bytes = 500\n",
    ".ruttla/baseline.toml": EXPIRED,
}


def scan(root: str, fmt: str) -> str:
    args = [part for check in CHECKS for part in ("--check", check)]
    out = cli(root, *args, "--max-findings", "1", "--format", fmt).stdout
    # abspath: Unter Windows meldet die CLI den Pfad mit einheitlichen Trennzeichen.
    for spelling in {root, os.path.abspath(root), os.path.realpath(root)}:
        out = out.replace(json.dumps(spelling)[1:-1], "<ROOT>").replace(spelling, "<ROOT>")
    # Trennzeichen des Systems im absoluten Profilpfad.
    return out.replace("<ROOT>\\\\", "<ROOT>/").replace(json.dumps(__version__), '"<VERSION>"')


def closed(node):
    """Schema-Kopie, die jedes nicht beschriebene Feld ablehnt."""
    if isinstance(node, list):
        return [closed(item) for item in node]
    if not isinstance(node, dict):
        return node
    out = {key: closed(value) for key, value in node.items()}
    if node.get("type") == "object" and "properties" in node:
        out["additionalProperties"] = False
    return out


def problems(document: dict, schema: dict) -> list[str]:
    """Meldungen gegen die eine passende Berichtsart, nicht nur „oneOf“."""
    kind = "runnerStateReport" if "runner_state" in document else "scanReport"
    target = {"$defs": schema["$defs"], "$ref": f"#/$defs/{kind}"}
    return [f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
            for e in jsonschema.Draft202012Validator(target).iter_errors(document)]


class GoldenReports(unittest.TestCase):
    maxDiff = None

    def check_golden(self, name: str, actual: str) -> None:
        path = GOLDEN / name
        if os.environ.get("RUTTLA_UPDATE_REPORTS") == "1":
            path.write_text(actual, encoding="utf-8", newline="\n")
        self.assertEqual(actual, path.read_text(encoding="utf-8"))

    def test_reports_match_golden(self) -> None:
        with make_tree(TREE) as root:
            for fmt, name in FILES.items():
                with self.subTest(format=fmt):
                    self.check_golden(name, scan(root, fmt))

    def test_runner_state_matches_golden(self) -> None:
        with make_tree({"a.py": "x = 1\n"}) as root:
            self.check_golden(RUNNER_STATE, scan(root + "/fehlt", "json"))

    def test_golden_exercises_every_group(self) -> None:
        # Leere Listen belegen kein Format.
        report = json.loads((GOLDEN / FILES["json"]).read_text(encoding="utf-8"))
        self.assertEqual({r["status"] for r in report["results"]}, {"fail", "unmeasured"})
        self.assertGreater(report["blocking_findings"], 0)
        self.assertGreater(report["advisory_findings"], 0)
        self.assertGreater(report["findings_truncated"], 0)
        self.assertTrue(report["coverage"]["files_skipped"])
        self.assertTrue(report["baseline"]["expired"])


@unittest.skipIf(jsonschema is None, "jsonschema not installed")
class ReportSchema(unittest.TestCase):
    def golden(self) -> list[dict]:
        return [json.loads((GOLDEN / name).read_text(encoding="utf-8"))
                for name in (FILES["json"], RUNNER_STATE)]

    def test_golden_reports_validate_and_every_field_is_described(self) -> None:
        for document in self.golden():
            self.assertEqual(list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(document)), [])
            self.assertEqual(problems(document, closed(SCHEMA)), [])

    def test_new_required_field_or_undescribed_field_is_red(self) -> None:
        for document, kind in zip(self.golden(), ("scanReport", "runnerStateReport")):
            schema = copy.deepcopy(SCHEMA)
            schema["$defs"][kind]["required"].append("neu")
            self.assertTrue(problems(document, schema))
            self.assertTrue(problems({**document, "neu": 1}, closed(SCHEMA)))

    def test_active_baseline_is_described(self) -> None:
        today = dt.date.today()
        dates = f"added = {today}\nexpires = {today + dt.timedelta(days=30)}\n"
        text = EXPIRED.split("added")[0] + dates
        with make_tree({**TREE, ".ruttla/baseline.toml": text}) as root:
            report = json.loads(scan(root, "json"))
        self.assertEqual(len(report["baseline"]["stale"]), 1)
        self.assertEqual(problems(report, closed(SCHEMA)), [])

    def test_sarif_golden_validates_against_official_schema(self) -> None:
        path = os.environ.get("RUTTLA_SARIF_SCHEMA")
        if not path:
            self.skipTest("set RUTTLA_SARIF_SCHEMA")
        with open(path, encoding="utf-8") as fh:
            schema = json.load(fh)
        document = json.loads((GOLDEN / FILES["sarif"]).read_text(encoding="utf-8"))
        validator = jsonschema.validators.validator_for(schema)(schema)
        self.assertEqual([e.message for e in validator.iter_errors(document)], [])


class AgentRecords(unittest.TestCase):
    """Jede Zeilenart des Agent-Formats steht mit Feldzahl in docs/CONTRACTS.md."""

    def documented(self) -> dict[str, int]:
        section = (REPO / "docs" / "CONTRACTS.md").read_text(encoding="utf-8") \
            .split("## Agent format\n", 1)[1].split("\n## ", 1)[0]
        rows = re.findall(r"^\| ((?:`[A-Z_]+`(?: / )?)+) \| (.+) \|$", section, re.M)
        return {kind: 1 + len(fields.split(" · "))
                for kinds, fields in rows for kind in re.findall(r"[A-Z_]+", kinds)}

    def test_every_emitted_record_is_documented(self) -> None:
        report = json.loads((GOLDEN / FILES["json"]).read_text(encoding="utf-8"))
        report["coverage"]["files_skipped_broken_symlink"] = ["a\tb"]
        report["platforms_without_pack"] = ["unity"]
        failed = next(r for r in report["results"] if r["findings"])
        report["results"].append({**failed, "status": "error", "reason": "x\ny",
                                  "findings": [{**failed["findings"][0], "severity": "info"}]})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            print_agent(report)
        lines = out.getvalue().splitlines()[1:]
        lines += (GOLDEN / FILES["agent"]).read_text(encoding="utf-8").splitlines()[1:]
        with make_tree({}) as root:
            lines += cli(root + "/fehlt", "--format", "agent").stdout.splitlines()
            lines += cli(root, "--format", "agent", "--changed-only").stdout.splitlines()
        documented = self.documented()
        for line in lines:
            kind, *fields = line.split("\t")
            self.assertEqual(1 + len(fields), documented.get(kind), line)
        emitted = {line.split("\t")[0] for line in lines}
        # Ein neues print im Quelltext, das oben niemand auslöst, fällt hier auf.
        source = "".join((REPO / "src" / "ruttla" / name).read_text(encoding="utf-8")
                         for name in ("reporting/agent.py", "cli.py"))
        in_source = set(re.findall(r'"([A-Z_]{4,})\\t', source))
        self.assertLessEqual(in_source, emitted)
        self.assertEqual(emitted | {"RUNNER_UNMEASURED"}, set(documented))


if __name__ == "__main__":
    unittest.main()
