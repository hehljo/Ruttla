#!/usr/bin/env python3
"""Differenz-Gate über den öffentlichen Referenzkorpus (R3-4, P10-T004) — tokenfrei.

  diff_corpus.py --check [--work DIR]   messen und gegen den Soll-Stand vergleichen
  diff_corpus.py --write [--work DIR]   Soll-Stand neu schreiben (Diff im Commit ansehen)

Der Korpus besteht nur aus Dateien dieses Repos: die Fixture-Bäume unter
``tests/fixtures/packs``, die gemischten Projekte in ``CASES``, die Proben jeder
deklarativen Regel und das Repo selbst. Drei Vergleiche:

  inventory   Python gegen Rust, je Baum
  detect      Python gegen Rust, je Baum, und (außer dem Repo selbst) gegen
              den Soll-Stand
  findings    Befunde jeder deklarativen Regel gegen den Soll-Stand. Einen
              Python-Check gleicher ID gibt es nach dem Port nicht mehr; der
              eingefrorene Stand ersetzt ihn. Läuft gerade ein Port, wird
              zusätzlich Python gegen Rust verglichen.

Der Soll-Stand hält Status, Schwere, Datei und Zeile fest, keinen Wortlaut.

Exit 0 = gleich · 1 = abweichend · 2 = nicht gemessen (kein Engine-Binary).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import engine_diff  # noqa: E402  (setzt auch den Importpfad auf src/)

from ruttla import declarative  # noqa: E402
from ruttla.config import Config  # noqa: E402
from ruttla.context import Context  # noqa: E402
from ruttla.engine import load_checks  # noqa: E402

EXIT_OK, EXIT_DIFF, EXIT_UNMEASURED = 0, 1, 2
PACKS = REPO / "tests" / "fixtures" / "packs"
GOLDEN = REPO / "tests" / "golden" / "engine_corpus.json"
# Jeder Auftrag ist fast nur Warten auf einen Engine-Prozess.
WORKERS = min(4, os.cpu_count() or 1)

# Gemischte Projekte, die in echten Repos vorkommen (Mindestfälle P10-T004).
CASES: dict[str, dict[str, str]] = {
    "godot_ios_export": {
        "project.godot": "config_version=5\n",
        "scenes/player.gd": "extends Node\n",
        "ios/Game.xcodeproj/project.pbxproj": "// !$*UTF8*$!\n",
        "ios/Game/AppDelegate.swift": "import UIKit\n",
    },
    "godot_unreal_unity": {
        "gd/project.godot": "config_version=5\n",
        "gd/main.gd": "extends Node\n",
        "ue/Shooter.uproject": "{}\n",
        "ue/Source/Shooter.Build.cs": "class B {}\n",
        "ue/Source/A.h": "UCLASS()\nclass A {};\n",
        "un/ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 6000.0\n",
        "un/Assets/Player.cs": "class Player {}\n",
    },
    "swift_python_tools": {
        "App.xcodeproj/project.pbxproj": "// !$*UTF8*$!\n",
        "App/Main.swift": "import SwiftUI\n",
        "tools/sync.py": "print('ok')\n",
    },
    "web_supabase": {
        "package.json": "{}\n",
        "src/app.tsx": "export const App = () => null\n",
        "supabase/config.toml": "project_id = \"demo\"\n",
        "supabase/migrations/20260101000000_init.sql": "create table a (id int);\n",
    },
    "flutter": {
        "pubspec.yaml": "name: demo\n",
        "lib/main.dart": "void main() {}\n",
    },
    "python_raspberry": {
        "sensor.py": "import gpiozero\n",
        "util.py": "x = 1\n",
    },
}


def write_tree(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        # Bytes, damit Windows CRLF-Proben nicht umschreibt.
        path.write_bytes(content.encode("utf-8"))
    return root


def corpus_trees(work: Path) -> dict[str, Path]:
    trees = {f"packs/{p.parent.name}/{p.name}": p
             for p in sorted(PACKS.glob("*/*")) if p.is_dir()}
    for name, files in CASES.items():
        trees[f"cases/{name}"] = write_tree(work / "cases" / name, files)
    trees["ruttla"] = REPO
    return trees


def compare_trees(binary: Path, trees: dict[str, Path]) -> tuple[dict, list[str]]:
    """Inventar und Erkennung in beiden Sprachen; gibt die Erkennung je Baum zurück."""
    def one(item: tuple[str, Path]) -> tuple[str, dict, list[str]]:
        name, root = item
        config = Config()
        files = engine_diff.python_inventory(str(root), config)
        problems = [f"inventory {name}: {p}" for p in engine_diff.diff(
            files, engine_diff.engine_inventory(binary, str(root), config))]
        if not files.get("files"):
            problems.append(f"inventory {name}: null Dateien")
        found = engine_diff.python_detect(str(root), config)
        problems += [f"detect {name}: {p}" for p in engine_diff.diff(
            found, engine_diff.engine_detect(binary, str(root), config))]
        return name, found, problems

    with ThreadPoolExecutor(WORKERS) as pool:
        done = list(pool.map(one, trees.items()))
    # Das eigene Repo wächst mit jeder Fixture: nur Python gegen Rust, kein Soll-Stand.
    return {name: found for name, found, _ in done if name != "ruttla"}, [p for *_, ps in done for p in ps]


def _project(result) -> dict:
    return {"status": result.status.value,
            "findings": sorted(f"{f.severity.value} {f.file or ''}:{f.line or 0}"
                               for f in result.findings)}


def measure_findings(trees: dict[str, Path], work: Path) -> tuple[dict, list[str]]:
    """Befunde aller deklarativen Regeln über die Bäume und ihre eigenen Proben."""
    rules = declarative.read_rules()
    ids = sorted(r["id"] for r in rules)
    jobs = [(name, root, ids, None) for name, root in trees.items() if name != "ruttla"]
    sources = {p.stem: p for p in declarative.rules_dir().rglob("*.toml")}
    for rule in rules:
        # Eigener Ordner je Regel: sonst übersetzt jeder Probenlauf alle Regeln neu.
        alone = work / "regel" / rule["id"]
        alone.mkdir(parents=True)
        shutil.copyfile(sources[rule["id"]], alone / f"{rule['id']}.toml")
        for n, case in enumerate(rule.get("fixtures", [])):
            name = f"rules/{rule['id']}/{n:02}"
            jobs.append((name, write_tree(work / name, case["files"]),
                         [rule["id"]], alone))

    def one(job: tuple[str, Path, list[str], Path | None]) -> tuple[str, dict, list[str]]:
        name, root, wanted, rules_dir = job
        ctx = Context(root=str(root), config=Config())
        results = declarative.run_engine_rules(ctx, wanted, rules=rules_dir)
        problems = []
        shadowed = [cid for cid in wanted if cid in declarative.SHADOWED]
        if shadowed:
            old = engine_diff.python_findings(str(root), Config(), shadowed)
            new = engine_diff.engine_findings(str(root), Config(), shadowed)
            problems = [f"findings {name}: {cid}: {p}" for cid in shadowed
                        for p in engine_diff.diff_findings(old[cid], new[cid])]
        return name, {cid: _project(results[cid]) for cid in wanted}, problems

    with ThreadPoolExecutor(WORKERS) as pool:
        done = list(pool.map(one, jobs))
    findings: dict[str, dict] = {}
    for name, per_rule, _ in done:
        for cid, result in per_rule.items():
            findings.setdefault(cid, {})[name] = result
    problems = [p for *_, ps in done for p in ps]
    # Eine Regel ohne einen einzigen Befund im Korpus wäre nur scheinbar verglichen.
    problems += [f"findings {cid}: kein Befund im ganzen Korpus" for cid in ids
                 if not any(r["findings"] for r in findings[cid].values())]
    if not ids:
        problems.append("findings: null Regeln")
    return findings, problems


def compare_frozen(kind: str, want: dict, got: dict) -> list[str]:
    """Abweichungen vom Soll-Stand, eine Zeile je Baum bzw. Regel und Baum."""
    out = []
    for key in sorted(set(want) | set(got)):
        if key not in want:
            out.append(f"{kind} {key}: fehlt im Soll-Stand (diff_corpus.py --write)")
        elif key not in got:
            out.append(f"{kind} {key}: steht im Soll-Stand, wurde aber nicht gemessen")
        elif want[key] != got[key]:
            for part in sorted(set(want[key]) | set(got[key])):
                a, b = want[key].get(part), got[key].get(part)
                if a != b:
                    out.append(f"{kind} {key}: {part}: soll {a} ist {b}"[:400])
    return out


def run(work: Path, binary: Path, write: bool) -> int:
    load_checks()
    trees = corpus_trees(work)
    detected, problems = compare_trees(binary, trees)
    findings, more = measure_findings(trees, work)
    problems += more
    got = {"detect": detected, "findings": findings}
    if write:
        if not problems:
            GOLDEN.write_text(json.dumps(got, indent=1, sort_keys=True, ensure_ascii=False)
                              + "\n", encoding="utf-8", newline="\n")
            print(f"Soll-Stand geschrieben: {GOLDEN}")
    elif not GOLDEN.is_file():
        problems.append(f"Soll-Stand fehlt: {GOLDEN}")
    else:
        want = json.loads(GOLDEN.read_text(encoding="utf-8"))
        for kind, measured in got.items():
            problems += compare_frozen(kind, want.get(kind, {}), measured)
    for p in problems:
        print(f"✗ {p}")
    runs = sum(len(v) for v in findings.values())
    print(f"Korpus: {len(trees)} Bäume, {len(findings)} Regeln in {runs} Messungen, "
          f"{len(problems)} Abweichungen")
    return EXIT_DIFF if problems else EXIT_OK


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    ap.add_argument("--work", help="Arbeitsordner des Aufrufers (räumt ihn selbst auf)")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    binary = engine_diff.default_engine()
    if binary is None or not binary.is_file():
        print("NICHT GEMESSEN: ruttla-engine nicht gebaut (cargo build in engine/)")
        return EXIT_UNMEASURED
    # Alle drei Vergleiche müssen dasselbe Binary messen.
    os.environ["RUTTLA_ENGINE_BIN"] = str(binary)
    if args.work:
        return run(Path(os.path.realpath(args.work)), binary, args.write)
    with tempfile.TemporaryDirectory(prefix="ruttla-korpus-") as tmp:
        return run(Path(os.path.realpath(tmp)), binary, args.write)


if __name__ == "__main__":
    sys.exit(main())
