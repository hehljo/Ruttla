#!/usr/bin/env python3
"""Generiert Zählwerte und die README-Versionszeilen (R1-3, R5-2).

Misst Regeln und Packs (Katalog), Sabotage-Proben und Checks (`ruttla --self-test`)
sowie die gesammelten Unittests (Collect, ohne Lauf). Leitet die README-Versionslinie
aus der Paketversion ab und schreibt die Ergebnisse in die markierten Blöcke.

    python scripts/gen_counts.py           # Blöcke schreiben
    python scripts/gen_counts.py --check   # Exit 1 bei abweichenden Blöcken

Exit: 0 aktuell bzw. geschrieben · 1 Abweichung · 2 nicht gemessen.
Exit 2 ist nie Erfolg: fehlende Messung, fehlender Marker, Null als Ergebnis.
docs/RULES.md bleibt bei `gen_rule_docs.py` (dort schon generiert und gegated).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BEGIN = "<!-- ruttla:counts:begin -->"
END = "<!-- ruttla:counts:end -->"
SELFTEST_TIMEOUT_S = 900


class Unmeasured(Exception):
    """Eine Zahl ließ sich nicht ehrlich messen — Exit 2, nie grün."""


@dataclass(frozen=True)
class Target:
    path: str  # relativ zum Repo
    template: str  # Zeilen zwischen BEGIN und END; {Schlüssel} aus measure()
    block: str = "counts"


# Eine Quelle für alle Zählwerte-Blöcke. Neue Zählwerte nur hier erfassen.
TARGETS = (
    Target("README.md",
           "> Zählwerte (generiert): {rules} Regeln in {packs} Packs · "
           "{probes_ok}/{probes_total} Sabotage-Proben · {tests} Tests gesammelt\n"),
    Target("README.md",
           "> Release line: {release}. German version: [README.de.md](README.de.md).\n", "version"),
    Target("README.de.md",
           "> Versionslinie: {release}.\n", "version"),
    Target("STATUS.md",
           "- Tests gesammelt: {tests} (Collect, nicht ausgeführt)\n"
           "- self-test: {probes_ok}/{probes_total} Proben, {checks_with_probes}/{checks} Checks in beiden Richtungen\n"),
    Target("docs/TESTING.md",
           "- {tests} Runner-Unittests (gesammelt)\n"
           "- {probes_ok}/{probes_total} Self-Test-Proben\n"
           "- {checks_with_probes}/{checks} Checks mit beiden Richtungen\n"),
    Target("docs/CURRENT_STATE.md",
           "- {checks_with_probes} von {checks} Checks besitzen Self-Test-Proben\n"),
)

_SELF_CHECKS = re.compile(r"(\d+) Checks registriert, (\d+) mit Sabotage-Proben")
_SELF_PROBES = re.compile(r"BESTANDEN: (\d+)/(\d+) Sabotage-Proben")


def _positive(name: str, value: int) -> int:
    if value <= 0:
        raise Unmeasured(f"{name} = {value}: ungültig, nochmal messen")
    return value


def measure(root: Path = REPO) -> dict[str, int | str]:
    """Liefert alle Zählwerte oder wirft Unmeasured."""
    src = str(root / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from ruttla import __version__
    from ruttla.catalog import catalog
    from ruttla.engine import load_checks
    from ruttla.stats import ENV_DIR

    load_checks()
    rules = catalog()
    release = re.match(r"[0-9]+\.[0-9]+\.[0-9]+", __version__)
    if release is None:
        raise Unmeasured(f"Versionslinie aus {__version__!r} nicht lesbar")
    counts: dict[str, int | str] = {
        "release": release.group(),
        "rules": _positive("Regeln", len(rules)),
        "packs": _positive("Packs", len({r["pack"] for r in rules})),
    }

    with tempfile.TemporaryDirectory(prefix="gen-counts-stats-") as stats:
        env = dict(os.environ, PYTHONPATH=src, **{ENV_DIR: stats})
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "ruttla", "--self-test"],
                cwd=root, env=env, capture_output=True, text=True,
                timeout=SELFTEST_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired as exc:
            raise Unmeasured(f"--self-test Timeout nach {exc.timeout} s") from exc
    if proc.returncode != 0:
        raise Unmeasured(f"--self-test Exit {proc.returncode}")
    out = proc.stdout
    m_checks = _SELF_CHECKS.search(out)
    m_probes = _SELF_PROBES.search(out)
    if not m_checks or not m_probes:
        raise Unmeasured("--self-test-Ausgabe nicht lesbar")
    counts["checks"] = _positive("Checks", int(m_checks.group(1)))
    counts["checks_with_probes"] = int(m_checks.group(2))
    counts["probes_ok"] = int(m_probes.group(1))
    counts["probes_total"] = _positive("Proben", int(m_probes.group(2)))
    if counts["probes_ok"] != counts["probes_total"]:
        raise Unmeasured("Self-Test nicht vollständig grün")

    tests_dir = root / "tests"
    for entry in (str(tests_dir), src):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    counts["tests"] = count_tests(tests_dir)
    return counts


def count_tests(tests_dir: Path) -> int:
    """Gesammelte Tests. Ein nicht ladbares Modul zählte sonst als ein Test."""
    loader = unittest.TestLoader()
    suite = loader.discover(str(tests_dir), top_level_dir=str(tests_dir))
    if loader.errors:
        raise Unmeasured("Testmodul nicht ladbar: " + loader.errors[0].strip().splitlines()[-1])
    return _positive("Tests", suite.countTestCases())


def render(template: str, counts: dict[str, int | str]) -> str:
    return template.format(**counts)


def apply(text: str, template: str, counts: dict[str, int | str], label: str,
          block: str = "counts") -> str:
    """Ersetzt den Block; ohne genau einen Marker-Block: Unmeasured."""
    begin = BEGIN if block == "counts" else f"<!-- ruttla:{block}:begin -->"
    end = END if block == "counts" else f"<!-- ruttla:{block}:end -->"
    pattern = re.compile(re.escape(begin) + r"\n(.*?)" + re.escape(end), re.DOTALL)
    found = pattern.findall(text)
    if len(found) != 1:
        raise Unmeasured(f"{label}: {len(found)} Marker-Blöcke statt 1")
    body = render(template, counts)
    return pattern.sub(lambda _m: begin + "\n" + body + end, text, count=1)


def run(root: Path, counts: dict[str, int | str], targets: tuple[Target, ...], check: bool) -> int:
    stale: list[str] = []
    for target in targets:
        path = root / target.path
        if not path.exists():
            raise Unmeasured(f"{target.path} fehlt")
        text = path.read_text(encoding="utf-8")
        new = apply(text, target.template, counts, target.path, target.block)
        if new != text:
            if target.path not in stale:
                stale.append(target.path)
            if not check:
                path.write_text(new, encoding="utf-8", newline="\n")
    if check:
        if stale:
            print("Generierte Blöcke weichen ab: " + ", ".join(stale)
                  + " — python scripts/gen_counts.py", file=sys.stderr)
            return 1
        print("Zählwerte und Versionszeilen aktuell.")
        return 0
    print("geschrieben: " + (", ".join(stale) if stale else "keine Änderung"))
    return 0


def main(argv: list[str]) -> int:
    check = "--check" in argv
    try:
        counts = measure()
        return run(REPO, counts, TARGETS, check)
    except Unmeasured as exc:
        print(f"NICHT GEMESSEN: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
