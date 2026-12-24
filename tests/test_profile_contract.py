"""Profil- und Baseline-Vertrag (K3): Schlüssel, Versionen, Alias und Ablehnungen.

Die Golden-Dateien sind von Hand geschrieben, kein Abzug des Codes: wer einen
Schlüssel ergänzt, trägt ihn in ``profile_contract.json``, ``profile_full.toml``
und ``docs/CONTRACTS.md`` ein.
"""

from __future__ import annotations

import json
import re
import tomllib
import unittest

from _support import REPO, cli, cli_json, make_tree

from ruttla import baseline
from ruttla.config import PROFILE_KEYS, SUPPORTED_CONFIG_VERSIONS, Config
from ruttla.models import ConfigError

GOLDEN = REPO / "tests" / "golden"
CONTRACT = json.loads((GOLDEN / "profile_contract.json").read_text(encoding="utf-8"))
FULL = (GOLDEN / "profile_full.toml").read_text(encoding="utf-8")
BASELINE = (GOLDEN / "baseline.toml").read_text(encoding="utf-8")
SECTIONS = (REPO / "docs" / "CONTRACTS.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    return SECTIONS.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]


class ProfileContract(unittest.TestCase):
    def test_keys_and_versions_are_frozen(self) -> None:
        actual = {name: sorted(keys) if keys is not None else None
                  for name, keys in PROFILE_KEYS.items()}
        self.assertEqual(actual, CONTRACT["tables"])
        self.assertEqual(sorted(SUPPORTED_CONFIG_VERSIONS), CONTRACT["config_versions"])

    def test_full_profile_uses_every_key(self) -> None:
        data = tomllib.loads(FULL)
        self.assertEqual(set(data), {*PROFILE_KEYS, "config_version"})
        for name, keys in PROFILE_KEYS.items():
            if keys is not None:
                self.assertEqual(set(data[name]), keys)

    def test_both_names_give_the_same_effective_profile(self) -> None:
        for name in CONTRACT["file_names"]:
            with self.subTest(name=name), make_tree({name: FULL}) as root:
                config = Config.load(root)
                self.assertTrue(config.profile_path.endswith(name))
                self.assertEqual({key: getattr(config, key) for key in CONTRACT["effective"]},
                                 CONTRACT["effective"])

    def test_unknown_key_is_never_ignored(self) -> None:
        # An jeder Stelle, an der ein Schlüssel stehen kann — auch neben gültigen.
        data = tomllib.loads(FULL)
        cases = {"top": {**data, "unbekannt": 1}}
        for name, keys in PROFILE_KEYS.items():
            if keys is not None:
                cases[name] = {**data, name: {**data[name], "unbekannt": 1}}
        self.assertEqual(len(cases), 4)
        for where, case in cases.items():
            with self.subTest(where=where), self.assertRaisesRegex(ConfigError, "unbekannt"):
                Config.from_mapping(case)

    def test_rejected_profiles(self) -> None:
        for name, case in CONTRACT["rejected"].items():
            with self.subTest(case=name), make_tree({".ruttla.toml": case["toml"],
                                                     "a.py": "x = 1\n"}) as root:
                code, report = cli_json(root)
                self.assertEqual((code, report["runner_state"]["id"]), (3, "invalid_config"))
                self.assertIn(case["message"], report["runner_state"]["message"])

    def test_known_ids_prefixes_and_hub_ids_are_accepted(self) -> None:
        profile = ('[severity]\n"docs.*" = "warning"\n"hub.weg.regel" = "off"\n'
                   '"secrets.hardcoded_credential" = "error"\n')
        with make_tree({".ruttla.toml": profile, "a.py": "x = 1\n"}) as root:
            proc = cli(root, "--check", "secrets.hardcoded_credential", "--format", "agent")
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_docs_name_every_key(self) -> None:
        text = section("Profile (`.ruttla.toml`)")
        documented = set(re.findall(r"^\| `([\w.]+)", text, re.M))
        expected = {f"{name}.{key}" for name, keys in PROFILE_KEYS.items() for key in keys or ()}
        self.assertEqual(documented, expected | {"config_version", "severity"})


class BaselineContract(unittest.TestCase):
    def test_golden_round_trips_byte_for_byte(self) -> None:
        entries = baseline.parse(BASELINE)
        self.assertEqual(len(entries), 2)
        self.assertEqual(baseline.render(entries), BASELINE)

    def test_every_deviation_is_rejected(self) -> None:
        cases = {
            "unbekannter Schlüssel oben": BASELINE.replace("schema =", "neu = 1\nschema =", 1),
            "unbekannter Schlüssel im Eintrag": BASELINE.replace("count =", "neu = 1\ncount =", 1),
            "andere Version": BASELINE.replace("ruttla-baseline/1", "ruttla-baseline/2"),
            "ohne Version": re.sub(r"^schema.*\n", "", BASELINE, flags=re.M),
            "Datum als Text": re.sub(r"^expires = (.*)$", r'expires = "\1"', BASELINE, flags=re.M),
            "doppelt": BASELINE + BASELINE.split("\n\n", 1)[1],
        }
        for key in sorted(baseline._ENTRY_KEYS):
            cases[f"ohne {key}"] = re.sub(rf"^{key} = .*\n", "", BASELINE, count=1, flags=re.M)
        for name, text in cases.items():
            with self.subTest(case=name):
                self.assertNotEqual(text, BASELINE)
                with self.assertRaises(ConfigError):
                    baseline.parse(text)

    def test_docs_name_every_key(self) -> None:
        text = section("Baseline (`.ruttla/baseline.toml`)")
        self.assertIn(baseline.BASELINE_SCHEMA, text)
        documented = set(re.findall(r"^\| `(\w+)`", text, re.M))
        self.assertEqual(documented, baseline._ENTRY_KEYS)


if __name__ == "__main__":
    unittest.main()
