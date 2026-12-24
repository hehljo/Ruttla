"""Regelformat-Vertrag (K3, ADR-0012): Versionen, Schlüssel, Vorgaben und Aufzählungen.

Der Rust-Parser ist die Ausführung, ``schemas/rule-1.schema.json`` der Vertrag.
Wird ein Test hier nach einem neuen Schlüssel rot, braucht das Format eine
neue Version — nicht das Schema einen Eintrag.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

from _support import REPO, cli, make_tree, require_engine

from ruttla import hub
from ruttla.declarative import RULE_FORMAT, RULE_FORMATS, EngineError, read_rules

try:  # optional dev dependency
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None

SCHEMA = json.loads((REPO / "schemas" / "rule-1.schema.json").read_text(encoding="utf-8"))
GOLDEN = (REPO / "tests" / "golden" / "rule_format_1.toml").read_text(encoding="utf-8")
PARSER = (REPO / "engine" / "src" / "rules.rs").read_text(encoding="utf-8")
DOC = (REPO / "docs" / "RULE_FORMAT.md").read_text(encoding="utf-8")
STRUCTS = {"RawRule": SCHEMA, "RawScope": SCHEMA["$defs"]["scope"], "RawMatch": SCHEMA["$defs"]["match"],
           "RawExclude": SCHEMA["$defs"]["exclude"], "RawFixture": SCHEMA["$defs"]["fixture"]}
# Wert von `#[serde(default = "…")]` bzw. `#[serde(default)]` je Typ.
NAMED_DEFAULTS = {"yes": True, "on_match": "match"}
TYPE_DEFAULTS = {"bool": False, "String": "", "usize": 0}
FIELD = re.compile(r'((?:\s*#\[serde\([^\n]*\)\]\n)*)\s*(?:pub )?(\w+): ([^\n]+),\n')
UNKNOWN = "ruttla-rule/2"


def with_format(value: str | None) -> str:
    line = f'format = "{RULE_FORMAT}"\n'
    assert line in GOLDEN
    return GOLDEN.replace(line, "" if value is None else f'format = "{value}"\n')


def rust_fields(struct: str) -> dict[str, tuple[bool, object]]:
    """Schlüssel → (Pflicht, Vorgabe) aus der Strukturdefinition des Parsers."""
    body = re.search(rf"struct {struct} \{{\n(.*?)\n\}}", PARSER, re.S).group(1) + "\n"
    body = re.sub(r"^[ \t]*///.*\n", "", body, flags=re.M)
    out = {}
    for attrs, name, kind in FIELD.findall(body):
        rename = re.search(r'rename = "(\w+)"', attrs)
        named = re.search(r'default = "(\w+)"', attrs)
        default = None
        if named:
            default = NAMED_DEFAULTS[named.group(1)]
        elif "default" in attrs:
            default = [] if kind.startswith("Vec<") else TYPE_DEFAULTS.get(kind)
        out[rename.group(1) if rename else name] = ("default" not in attrs, default)
    return out


def rust_list(name: str) -> list[str]:
    return re.findall(r'"([^"]+)"', re.search(rf"pub const {name}: &\[&str\] = &\[(.*?)\];", PARSER).group(1))


class SchemaMatchesParser(unittest.TestCase):
    def test_keys_required_and_defaults(self) -> None:
        for struct, node in STRUCTS.items():
            with self.subTest(struct=struct):
                fields = rust_fields(struct)
                self.assertEqual(set(fields), set(node["properties"]))
                required = {k for k, (needed, _) in fields.items() if needed}
                if struct == "RawRule":
                    required.add("fixtures")  # Vorgabe leer, danach mit eigener Meldung abgelehnt
                self.assertEqual(required, set(node["required"]))
                self.assertEqual({k: d for k, (_, d) in fields.items() if d is not None and k != "fixtures"},
                                 {k: v["default"] for k, v in node["properties"].items() if "default" in v})

    def test_enums(self) -> None:
        rule, fixture = SCHEMA["properties"], SCHEMA["$defs"]["fixture"]["properties"]
        self.assertEqual(rust_list("RULE_FORMATS"), rule["format"]["enum"])
        self.assertEqual(rust_list("SEVERITIES"), rule["severity"]["enum"])
        self.assertEqual(rust_list("LIFECYCLES"), rule["lifecycle"]["enum"])
        self.assertEqual(rust_list("EXPECTS"), fixture["expect"]["enum"])

    def test_every_key_is_documented(self) -> None:
        for struct, node in STRUCTS.items():
            for key in node["properties"]:
                with self.subTest(struct=struct, key=key):
                    self.assertRegex(DOC, rf"`(?:\[[\w.]+\] |\[)?{key}\b|\[\[(?:match\.)?{key}\]\]|\[{key}\]|`\[fixtures\.{key}\]`")

    def test_golden_uses_every_key(self) -> None:
        rule = tomllib.loads(GOLDEN)
        parts = {"RawRule": [rule], "RawScope": [rule["scope"]], "RawMatch": [rule["match"]],
                 "RawExclude": rule["match"]["exclude"], "RawFixture": rule["fixtures"]}
        for struct, tables in parts.items():
            with self.subTest(struct=struct):
                self.assertEqual({k for t in tables for k in t}, set(STRUCTS[struct]["properties"]))

    @unittest.skipIf(jsonschema is None, "jsonschema nicht installiert")
    def test_schema_accepts_golden_and_shipped_rules(self) -> None:
        validator = jsonschema.Draft202012Validator(SCHEMA)
        rules = [tomllib.loads(GOLDEN), *read_rules()]
        self.assertGreater(len(rules), 5)
        for rule in rules:
            with self.subTest(rule=rule["id"]):
                self.assertEqual([e.message for e in validator.iter_errors(rule)], [])
        for broken in ({**rules[0], "neu": 1}, {**rules[0], "format": UNKNOWN}):
            self.assertTrue(list(validator.iter_errors(broken)))


class Versions(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _rules(self, text: str) -> Path:
        path = self.dir / "demo.every_key.toml"
        path.write_text(text, encoding="utf-8")
        return self.dir

    def _engine(self, command: str, *args: str) -> tuple[int, dict]:
        proc = subprocess.run([str(require_engine(self)), command, *args, "--rules", str(self.dir)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        return proc.returncode, json.loads(proc.stdout)

    def test_one_list_per_language(self) -> None:
        self.assertEqual(rust_list("RULE_FORMATS"), list(RULE_FORMATS))
        self.assertEqual(RULE_FORMATS, ("ruttla-rule/0", "ruttla-rule/1"))

    def test_shipped_rules_use_the_current_format(self) -> None:
        self.assertEqual({r["format"] for r in read_rules()}, {RULE_FORMAT})

    def test_both_names_give_identical_findings(self) -> None:
        with make_tree({"app.py": "wait(longer) wait(b)\nwait(ready)\n", "cli.py": "wait(x)\n"}) as root:
            seen = []
            for name in RULE_FORMATS:
                self._rules(with_format(name))
                self.assertEqual(self._engine("selftest")[0], 0, name)
                code, data = self._engine("scan", root)
                self.assertEqual(code, 0)
                seen.append(data["results"])
        self.assertEqual(seen[0], seen[1])
        result = seen[0][0]
        self.assertEqual((result["status"], result["units_examined"], result["unit_label"]),
                         ("fail", 2, "Demo-Dateien"))
        self.assertEqual([(f["file"], f["line"], f["message"], f["fix"], f["guideline"])
                          for f in result["findings"]],
                         [("app.py", 1, "Wartet lon… {fest}.", "`ready()` abfragen.", "DEMO §2")])

    def test_unknown_or_missing_version_is_rejected_everywhere(self) -> None:
        for value in (UNKNOWN, None):
            # Der unbekannte Schlüssel darf die Versionsmeldung nicht verdecken.
            text = with_format(value).replace("[scope]\n", "[scope]\nneu = 1\n")
            named = UNKNOWN if value else "format fehlt"
            with self.subTest(format=value):
                rules = self._rules(text)
                code, data = self._engine("check-rules")
                self.assertEqual(code, 3)
                with self.assertRaises(EngineError) as caught:
                    read_rules(rules)
                for message in (json.dumps(data, ensure_ascii=False), str(caught.exception)):
                    for part in ("demo.every_key.toml", named, *RULE_FORMATS):
                        self.assertIn(part, message)

    def test_scan_with_unreadable_project_rule_is_exit_three(self) -> None:
        body = GOLDEN.replace('id = "demo.every_key"', 'id = "hub.demo.every_key"')
        meta = "\n".join(f"{k} = {json.dumps(v)}" for k, v in {
            "format": hub.PACKAGE_FORMAT, "name": "demo", "version": "1.0.0", "description": "Demo",
            "evidence": ["https://example.org/1"], "license": "MIT"}.items())
        for name, expected in ((RULE_FORMATS[0], 1), (RULE_FORMAT, 1), (UNKNOWN, 3)):
            base = ".ruttla/packages/demo/"
            tree = {"app.py": "wait(a)\n", base + "package.toml": meta + "\n",
                    base + "rules/universal/hub.demo.every_key.toml": body.replace(RULE_FORMAT, name)}
            with self.subTest(format=name), make_tree(tree) as root:
                if expected == 1:
                    require_engine(self)
                proc = cli(root, "--check", "hub.demo.every_key", "--strict", "--format", "agent")
                self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                if expected == 3:
                    self.assertIn(UNKNOWN, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
