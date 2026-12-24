#!/usr/bin/env python3
"""Umgebungs- und Testgate der Rust-Engine (ADR-0011, P11-T001) — tokenfrei.

Vergleicht zuerst die Version des Python-Pakets mit der in engine/Cargo.toml
(R3-3; braucht keine Toolchain, eine Abweichung ist immer rot).

Prüft, ob die Toolchain die gemessene ``rust-version`` aus engine/Cargo.toml
erreicht, lässt dann ``cargo test --locked`` laufen und danach die
Python-Differenztests (``tests/test_engine_*.py``) gegen das gebaute Binary —
mit ``RUTTLA_ENGINE_REQUIRED=1``, damit ein fehlendes Binary dort rot wird
statt als übersprungener Test durchzurutschen. Letzter Schritt ist das
Differenz-Gate über den öffentlichen Korpus (``scripts/diff_corpus.py``, R3-4).

Vor dem Bauen wird der freie Platz gemessen. Der Arbeitsordner des Korpus wird
immer entfernt, auch nach Abbruch; ``engine/target`` bleibt als Build-Cache.

Exit 0 = bestanden · 1 = durchgefallen · 2 = nicht gemessen (Toolchain fehlt
oder ist älter als die MSRV, oder zu wenig Platz). ``--require`` macht aus "nicht gemessen" ein
Durchfallen — für CI, wo die Toolchain installiert sein MUSS.

"Null Tests gelaufen" ist rot, nicht grün: ein Runner, der nur den Exit-Code
von cargo liest, verbucht einen leeren Lauf als bestanden.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ENGINE = REPO / "engine"
INIT = REPO / "src" / "ruttla" / "__init__.py"

EXIT_OK, EXIT_FAILED, EXIT_UNMEASURED = 0, 1, 2
# Ein hängender Testprozess darf den Lauf nicht offen halten; die Ausgabe geht
# deshalb in eine Datei, nie in eine Pipe.
CARGO_TIMEOUT_S = 900
CORPUS_TIMEOUT_S = 300
# engine/target belegt nach Debug- und Release-Build 460 MB (24.12.2026).
MIN_FREE_GB = 2.0

_PACKAGE_VERSION = re.compile(r'^__version__\s*=\s*"([^"]+)"', re.M)
_RELEASE = re.compile(r"\d+\.\d+\.\d+(?![\d])")
_VERSION = re.compile(r"\brustc (\d+)\.(\d+)(?:\.(\d+))?")
_RESULT = re.compile(r"^test result: \w+\. (\d+) passed; (\d+) failed", re.M)


def msrv(cargo_toml: Path = ENGINE / "Cargo.toml") -> tuple[int, ...]:
    data = tomllib.loads(cargo_toml.read_text(encoding="utf-8"))
    raw = data["package"]["rust-version"]
    return tuple(int(p) for p in raw.split("."))


def version_state(init: Path = INIT, cargo_toml: Path = ENGINE / "Cargo.toml") -> tuple[int, str]:
    """(Exit, Grund): X.Y.Z von Paket und Engine müssen gleich sein.

    Vorabkennungen zählen nicht: PEP 440 (``1.0.0.dev0``) und SemVer
    (``1.0.0-dev.0``) schreiben sie verschieden.
    """
    m = _PACKAGE_VERSION.search(init.read_text(encoding="utf-8"))
    package = m.group(1) if m else ""
    engine = str(tomllib.loads(cargo_toml.read_text(encoding="utf-8"))["package"].get("version", ""))
    releases = [_RELEASE.match(v) for v in (package, engine)]
    text = f"__version__ {package or '?'}, engine/Cargo.toml {engine or '?'}"
    if None in releases:
        return EXIT_FAILED, f"Version nicht lesbar: {text}"
    if releases[0].group() != releases[1].group():
        return EXIT_FAILED, f"Versionen weichen ab: {text}"
    return EXIT_OK, f"Versionen gleich: {text}"


def parse_rustc_version(text: str) -> tuple[int, ...] | None:
    m = _VERSION.search(text)
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())


def toolchain_state(rustc_output: str | None, required: tuple[int, ...]) -> tuple[int, str]:
    """Reine Entscheidung: (Exit, Grund) aus der rustc-Ausgabe und der MSRV."""
    need = ".".join(map(str, required))
    hint = f"rustup toolchain install stable (mindestens {need})"
    if rustc_output is None:
        return EXIT_UNMEASURED, f"rustc/cargo nicht gefunden — {hint}"
    have = parse_rustc_version(rustc_output)
    if have is None:
        return EXIT_UNMEASURED, f"rustc-Version nicht lesbar: {rustc_output.strip()!r}"
    padded = required + (0,) * (3 - len(required))
    if have < padded:
        return EXIT_UNMEASURED, (f"rustc {'.'.join(map(str, have))} ist älter als "
                                 f"rust-version {need} — {hint}")
    return EXIT_OK, f"rustc {'.'.join(map(str, have))} ≥ {need}"


def count_tests(cargo_output: str) -> tuple[int, int]:
    passed = failed = 0
    for p, f in _RESULT.findall(cargo_output):
        passed += int(p)
        failed += int(f)
    return passed, failed


def _rustc_output() -> str | None:
    rustc, cargo = shutil.which("rustc"), shutil.which("cargo")
    if not rustc or not cargo:
        return None
    try:
        return subprocess.run([rustc, "--version"], capture_output=True,
                              text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None


def run_cargo_tests() -> tuple[int, str]:
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as log:
        try:
            proc = subprocess.run(
                ["cargo", "test", "--locked", "--quiet"], cwd=ENGINE,
                stdout=log, stderr=subprocess.STDOUT, timeout=CARGO_TIMEOUT_S,
            )
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = None
        log.seek(0)
        out = log.read()
    if code is None:
        return EXIT_FAILED, f"cargo test nach {CARGO_TIMEOUT_S}s abgebrochen"
    passed, failed = count_tests(out)
    if code != 0 or failed:
        tail = "\n".join(out.splitlines()[-30:])
        return EXIT_FAILED, f"cargo test fehlgeschlagen (Exit {code}):\n{tail}"
    if passed == 0:
        return EXIT_FAILED, "cargo test: null Tests gelaufen — das ist kein Bestehen"
    return EXIT_OK, f"cargo test: {passed} Tests bestanden"


def run_differential_tests() -> tuple[int, str]:
    binary = ENGINE / "target" / "debug" / ("ruttla-engine.exe" if os.name == "nt" else "ruttla-engine")
    if not binary.is_file():
        return EXIT_FAILED, f"Engine-Binary fehlt nach cargo test: {binary}"
    env = dict(os.environ, RUTTLA_ENGINE_REQUIRED="1", RUTTLA_ENGINE_BIN=str(binary))
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as log:
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_engine_*.py"],
                cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=CARGO_TIMEOUT_S,
            )
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = None
        log.seek(0)
        out = log.read()
    if code is None:
        return EXIT_FAILED, f"Differenztests nach {CARGO_TIMEOUT_S}s abgebrochen"
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    count = int(ran.group(1)) if ran else 0
    if code != 0:
        tail = "\n".join(out.splitlines()[-30:])
        return EXIT_FAILED, f"Differenztests fehlgeschlagen (Exit {code}):\n{tail}"
    if count == 0:
        return EXIT_FAILED, "Differenztests: null Tests gelaufen"
    return EXIT_OK, f"Differenztests: {count} Tests bestanden"


def space_state(paths: list[Path], min_gb: float) -> tuple[int, str]:
    """(Exit, Grund): jeder Ort, an den der Lauf schreibt, braucht ``min_gb``."""
    free = {p: shutil.disk_usage(p).free / 1024 ** 3 for p in paths}
    tight = [f"{p}: {gb:.1f} GB" for p, gb in free.items() if gb < min_gb]
    if tight:
        return EXIT_UNMEASURED, f"zu wenig Platz (mindestens {min_gb:g} GB) — {', '.join(tight)}"
    return EXIT_OK, f"{min(free.values()):.1f} GB frei"


def run_corpus_diff() -> tuple[int, str]:
    env = dict(os.environ, RUTTLA_ENGINE_BIN=str(
        ENGINE / "target" / "debug" / ("ruttla-engine.exe" if os.name == "nt" else "ruttla-engine")))
    # Der Ordner gehört diesem Prozess: nach einem Timeout könnte das
    # abgebrochene Kind ihn nicht mehr selbst entfernen.
    work = tempfile.mkdtemp(prefix="ruttla-korpus-")
    try:
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as log:
            try:
                code = subprocess.run(
                    [sys.executable, str(REPO / "scripts" / "diff_corpus.py"), "--check", "--work", work],
                    cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=CORPUS_TIMEOUT_S,
                ).returncode
            except subprocess.TimeoutExpired:
                return EXIT_FAILED, f"Differenz-Gate nach {CORPUS_TIMEOUT_S}s abgebrochen"
            log.seek(0)
            lines = log.read().splitlines()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if code != 0:
        # Das Binary wurde eben gebaut: auch "nicht gemessen" ist hier ein Fehler.
        return EXIT_FAILED, f"Differenz-Gate (Exit {code}):\n" + "\n".join(lines[-30:])
    return EXIT_OK, f"Differenz-Gate: {lines[-1] if lines else 'ohne Ausgabe'}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--require", action="store_true",
                    help="fehlende Toolchain = durchgefallen statt nicht gemessen")
    ap.add_argument("--min-free-gb", type=float, default=MIN_FREE_GB,
                    help="Platzgrenze vor dem Bauen (Standard %(default)s)")
    args = ap.parse_args(argv)

    worst, why = version_state()
    print(f"engine-gate: {'BESTANDEN' if worst == EXIT_OK else 'DURCHGEFALLEN'}: {why}")

    code, why = toolchain_state(_rustc_output(), msrv())
    if code != EXIT_OK:
        label = "DURCHGEFALLEN" if args.require else "NICHT GEMESSEN"
        print(f"engine-gate: {label}: {why}")
        return EXIT_FAILED if args.require or worst == EXIT_FAILED else code
    print(f"engine-gate: Toolchain {why}")

    code, why = space_state([ENGINE, Path(tempfile.gettempdir())], args.min_free_gb)
    if code != EXIT_OK:
        print(f"engine-gate: {'DURCHGEFALLEN' if args.require else 'NICHT GEMESSEN'}: {why}")
        return EXIT_FAILED if args.require or worst == EXIT_FAILED else code
    print(f"engine-gate: Platz {why}")

    # Alle Stufen laufen immer; eine rote erste Stufe verdeckt die nächste nicht.
    for step in (run_cargo_tests, run_differential_tests, run_corpus_diff):
        code, why = step()
        print(f"engine-gate: {'BESTANDEN' if code == EXIT_OK else 'DURCHGEFALLEN'}: {why}")
        worst = max(worst, code)
    return worst


if __name__ == "__main__":
    os.environ.setdefault("CARGO_TERM_COLOR", "never")
    sys.exit(main())
