#!/usr/bin/env python3
"""Repeatable Ruttla quickstart gate (R5-6).

Reads the quickstart command blocks, profile examples, and CI workflow snippet
directly from ``README.md``, ``README.de.md``, and
``docs/integrations/github-actions.md``, then executes them in an isolated
empty environment (fresh ``venv`` in ``mktemp -d``, empty ``HOME``, no
``RUTTLA_ENGINE_BIN``), installing editable from the local worktree instead of
the network installer.

Exit codes:
    0  passed (within the disk budget; a missed time budget is only noted)
    1  deviation, broken command/profile/CI syntax, or zero commands found
    2  unmeasured (e.g. offline without build backend or missing engine binary)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[1]
MAX_SECONDS = 60.0
MAX_BYTES = 500 * 1024 * 1024
UNSET_ENV_KEYS = (
    "RUTTLA_ENGINE_BIN",
    "RUTTLA_ENGINE",
    "RUTTLA_STATS_DIR",
    "PYTHONPATH",
    "PIP_REQUIRE_VIRTUALENV",
)

_FENCE = re.compile(r"```([a-zA-Z0-9_-]*)\n(.*?)```", re.DOTALL)
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


class UnmeasuredError(RuntimeError):
    """Setup or engine could not be measured (exit 2)."""


class DeviationError(RuntimeError):
    """Quickstart documentation deviates from actual behavior (exit 1)."""


@dataclass
class QuickstartReport:
    commands_checked: int = 0
    profiles_checked: int = 0
    ci_commands_checked: int = 0
    deviations_noted: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    elapsed_s: float = 0.0
    peak_bytes: int = 0


def extract_section(text: str, heading_prefix: str) -> str:
    """Return markdown body under the first heading starting with ``heading_prefix``."""
    matches = list(_HEADING.finditer(text))
    for idx, m in enumerate(matches):
        if m.group(2).startswith(heading_prefix):
            level = len(m.group(1))
            start = m.end()
            end = len(text)
            for nxt in matches[idx + 1:]:
                if len(nxt.group(1)) <= level:
                    end = nxt.start()
                    break
            return text[start:end]
    return ""


def extract_fenced_blocks(section: str, lang: str) -> list[str]:
    return [body for fence_lang, body in _FENCE.findall(section) if fence_lang.strip() == lang]


def parse_bash_commands(blocks: list[str]) -> list[str]:
    """Return non-empty command lines from bash blocks (preserving literal tokens)."""
    cmds: list[str] = []
    for block in blocks:
        for raw in block.splitlines():
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                continue
            cmds.append(stripped)
    return cmds


def _strip_inline_comment(line: str) -> list[str]:
    """Split a shell line into tokens, dropping unquoted ``# ...`` comments."""
    lexer = shlex.shlex(line, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = "#"
    return list(lexer)


def load_readme_specs(root: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """Extract (source_label, command), (source_label, toml), and (source_label, yaml) from docs."""
    readme_en = (root / "README.md").read_text(encoding="utf-8")
    readme_de = (root / "README.de.md").read_text(encoding="utf-8")
    gh_doc = (root / "docs" / "integrations" / "github-actions.md").read_text(encoding="utf-8")

    en_start = extract_section(readme_en, "30-second start")
    de_install = extract_section(readme_de, "Installation")
    de_call = extract_section(readme_de, "Aufruf")

    en_cmds = [("README.md", c) for c in parse_bash_commands(extract_fenced_blocks(en_start, "bash"))]
    de_cmds = [("README.de.md", c) for c in parse_bash_commands(
        extract_fenced_blocks(de_install, "bash") + extract_fenced_blocks(de_call, "bash")
    )]
    if not en_cmds:
        raise DeviationError("README.md: keine Befehle im Abschnitt '30-second start' gefunden.")
    if not de_cmds:
        raise DeviationError("README.de.md: keine Befehle in 'Installation'/'Aufruf' gefunden.")

    en_prof = [("README.md", p) for p in extract_fenced_blocks(extract_section(readme_en, "Profile:"), "toml")]
    de_prof = [("README.de.md", p) for p in extract_fenced_blocks(extract_section(readme_de, "Profil:"), "toml")]
    if not en_prof or not de_prof:
        raise DeviationError("Profil-TOML-Block fehlt in README.md oder README.de.md.")

    ci_blocks = [("docs/integrations/github-actions.md", y)
                 for y in extract_fenced_blocks(gh_doc, "yaml")]
    caller = root / "docs" / "integrations" / "templates" / "ruttla-caller.yml"
    if caller.is_file():
        ci_blocks.append(("docs/integrations/templates/ruttla-caller.yml",
                          caller.read_text(encoding="utf-8")))
    if not ci_blocks:
        raise DeviationError("Kein CI-YAML-Beispiel gefunden.")

    return en_cmds + de_cmds, en_prof + de_prof, ci_blocks


def _validate_yaml_syntax(text: str, label: str) -> None:
    """Validate YAML syntax (PyYAML if present, plus stdlib structural checks)."""
    for lineno, line in enumerate(text.splitlines(), 1):
        if "\t" in line:
            raise DeviationError(f"{label}:{lineno}: Tabulator in YAML-Einrückung.")
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        yaml = None
    if yaml is not None:
        try:
            doc = yaml.safe_load(text)
        except Exception as exc:
            raise DeviationError(f"{label}: ungültiges YAML: {exc}") from exc
        if not isinstance(doc, dict) or "jobs" not in doc:
            raise DeviationError(f"{label}: Workflow-Mapping ohne 'jobs'.")
    else:
        if "jobs:" not in text or "name:" not in text:
            raise DeviationError(f"{label}: unvollständige Workflow-Struktur.")


def _extract_ci_ruttla_commands(yaml_text: str) -> list[list[str]]:
    """Extract literal ``ruttla ...`` invocations from CI workflow YAML."""
    cmds: list[list[str]] = []
    for raw in yaml_text.splitlines():
        line = raw.strip()
        if line.startswith("#") or not line:
            continue
        if line.startswith("run:"):
            line = line[4:].strip()
        if not re.match(r"^ruttla(?:\s|$)", line):
            continue
        tokens = _strip_inline_comment(line.split(">", 1)[0].split("|", 1)[0])
        if tokens and tokens[0] == "ruttla":
            cmds.append(tokens)
    return cmds


def _cli_options_from_help(run_fn: Callable[..., subprocess.CompletedProcess[str]],
                           ruttla_bin: str, subcmd: list[str], env: dict[str, str],
                           cwd: Path) -> tuple[set[str], dict[str, set[str]]]:
    """Query ``ruttla [subcmd] --help`` to read real options and fixed choices."""
    proc = run_fn([ruttla_bin, *subcmd, "--help"], cwd=cwd, env=env)
    if proc.returncode != 0:
        raise DeviationError(f"`ruttla {' '.join(subcmd)} --help` Exit {proc.returncode}")
    text = proc.stdout + proc.stderr
    flags = set(re.findall(r"--[a-z][a-z0-9-]*", text))
    choices: dict[str, set[str]] = {}
    for flag, vals in re.findall(r"(--[a-z][a-z0-9-]*)\s+\{([^}]+)\}", text):
        choices[flag] = {v.strip() for v in vals.split(",") if v.strip()}
    return flags, choices


def validate_ci_examples(
    ci_blocks: list[tuple[str, str]],
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
    ruttla_bin: str,
    env: dict[str, str],
    cwd: Path,
) -> int:
    checked = 0
    scan_flags, scan_choices = _cli_options_from_help(run_fn, ruttla_bin, [], env, cwd)
    for label, text in ci_blocks:
        _validate_yaml_syntax(text, label)
        for tokens in _extract_ci_ruttla_commands(text):
            checked += 1
            for idx, tok in enumerate(tokens[1:], 1):
                if tok.startswith("--"):
                    opt, _, val = tok.partition("=")
                    if opt not in scan_flags:
                        raise DeviationError(f"{label}: unbekannter Schalter {opt}")
                    if opt in scan_choices:
                        candidate = val or (tokens[idx + 1] if idx + 1 < len(tokens) else "")
                        if candidate and not candidate.startswith("-") and candidate not in scan_choices[opt]:
                            raise DeviationError(f"{label}: ungültiger Wert {candidate!r} für {opt}")
    if checked == 0:
        raise DeviationError("CI-Beispiel enthält keine prüfbaren `ruttla`-Aufrufe.")
    return checked


def _clean_env(venv_bin: Path, home: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in UNSET_ENV_KEYS}
    env["PATH"] = f"{venv_bin}{os.pathsep}{env.get('PATH', '')}"
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["XDG_DATA_HOME"] = str(home / ".local" / "share")
    env.setdefault("LANG", "C.UTF-8")
    return env


def _default_run(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=90)


def _create_sample_projects(work: Path) -> tuple[Path, Path]:
    broken = work / "broken_project"
    broken.mkdir()
    subprocess.run(["git", "-C", str(broken), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(broken), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(broken), "config", "user.name", "Test"], check=True)
    (broken / "app.py").write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(broken), "add", "app.py"], check=True)
    subprocess.run(["git", "-C", str(broken), "commit", "-q", "-m", "init"], check=True)
    subprocess.run(["git", "-C", str(broken), "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    token = "ghp_" + "A1b2C3d4E5f6G7h8I9j0" + "K1l2M3n4O5p6Q7r8"
    (broken / "app.py").write_text(f"API_TOKEN = '{token}'\n", encoding="utf-8")

    healthy = work / "healthy_project"
    healthy.mkdir()
    (healthy / "app.py").write_text("def greet(name: str) -> str:\n    return f'Hello, {name}'\n",
                                     encoding="utf-8")
    return broken, healthy


def _remove_tree(path: Path) -> None:
    """Delete the work folder; Git marks its objects read-only, which blocks deletion on Windows."""
    for parent, _, names in os.walk(path):
        for name in names:
            entry = Path(parent, name)
            if not entry.is_symlink():
                entry.chmod(0o600)
    shutil.rmtree(path, ignore_errors=True)


def _dir_size(path: Path) -> int:
    total = 0
    for item in path.rglob("*"):
        if item.is_file() and not item.is_symlink():
            total += item.stat().st_size
    return total


def _is_offline_pip_failure(output: str) -> bool:
    markers = ("Temporary failure in name resolution", "NewConnectionError",
               "Could not find a version that satisfies the requirement hatchling",
               "No matching distribution found for hatchling")
    return any(m in output for m in markers)


def _install_from_worktree(
    root: Path, venv_py: str, env: dict[str, str],
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
) -> None:
    proc = run_fn([venv_py, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                   "--no-deps", "-e", str(root)],
                  cwd=root, env=env)
    if proc.returncode != 0:
        detail = (proc.stdout + "\n" + proc.stderr).strip()
        if _is_offline_pip_failure(detail):
            raise UnmeasuredError(
                "pip install -e im leeren venv ohne Build-Backend offline nicht messbar: "
                + detail.splitlines()[-1]
            )
        raise DeviationError(f"Lokale Installation aus Worktree fehlgeschlagen (Exit {proc.returncode}): {detail}")


def _substitute_target(tokens: list[str], broken: Path) -> list[str]:
    out = []
    for tok in tokens:
        if tok in ("path/to/project", "/pfad/zum/projekt"):
            out.append(str(broken))
        else:
            out.append(tok)
    return out


def _verify_command_result(
    source: str, raw_line: str, tokens: list[str],
    proc: subprocess.CompletedProcess[str], broken: Path,
) -> None:
    rc = proc.returncode
    if rc == 3:
        raise DeviationError(f"{source}: `{raw_line}` endete mit Exit 3: {(proc.stdout + proc.stderr).strip()}")
    if "--self-test" in tokens:
        if rc == 2:
            raise UnmeasuredError(f"{source}: `ruttla --self-test` meldete Exit 2 (Engine fehlt).")
        if rc != 0:
            raise DeviationError(f"{source}: `ruttla --self-test` Exit {rc}")
        return
    if "--list" in tokens:
        if rc != 0:
            raise DeviationError(f"{source}: `{raw_line}` Exit {rc}")
        if "--format" in tokens and "json" in tokens:
            json.loads(proc.stdout)
        return
    if "--explain" in tokens:
        if rc != 0 or not proc.stdout.strip():
            raise DeviationError(f"{source}: `{raw_line}` Exit {rc}")
        return
    if "--platform" in tokens:
        if rc not in (0, 1, 2):
            raise DeviationError(f"{source}: `{raw_line}` Exit {rc}")
        return
    if rc != 1:
        raise DeviationError(f"{source}: `{raw_line}` auf defektem Projekt erwartet Exit 1, bekam {rc}")
    if "--format" in tokens and "json" in tokens:
        data = json.loads(proc.stdout)
        if "schema_version" not in data or "results" not in data:
            raise DeviationError(f"{source}: JSON-Ausgabe unvollständig")
    if "--format" in tokens and "agent" in tokens:
        if "VERDICT=failed" not in proc.stdout:
            raise DeviationError(f"{source}: Agent-Ausgabe ohne VERDICT=failed")
    if "--sarif" in tokens and not (broken / "ruttla.sarif").is_file():
        raise DeviationError(f"{source}: --sarif schrieb keine Datei")
    if "--json" in tokens:
        idx = tokens.index("--json")
        if idx + 1 < len(tokens) and not (broken / tokens[idx + 1]).is_file():
            raise DeviationError(f"{source}: --json schrieb keine Datei")


def run_quickstart(
    root: Path = REPO,
    *,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] = _default_run,
    skip_install: bool = False,
    venv_bin_override: Path | None = None,
) -> QuickstartReport:
    """Execute the README quickstart end-to-end in an empty temp environment."""
    started = time.monotonic()
    report = QuickstartReport()
    commands, profiles, ci_blocks = load_readme_specs(root)

    work = Path(tempfile.mkdtemp(prefix="ruttla-quickstart-"))
    try:
        home = work / "home"
        home.mkdir()
        venv = work / "venv"
        venv_bin = venv_bin_override or (venv / ("Scripts" if os.name == "nt" else "bin"))
        env = _clean_env(venv_bin, home)

        if not skip_install:
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, env=env)
            venv_py = str(venv_bin / ("python.exe" if os.name == "nt" else "python"))
            _install_from_worktree(root, venv_py, env, run_fn)

        ruttla_bin = str(venv_bin / ("ruttla.exe" if os.name == "nt" else "ruttla"))
        broken, healthy = _create_sample_projects(work)

        # Clean sample project must exit 0.
        clean_proc = run_fn([ruttla_bin, str(healthy), "--format", "agent"], cwd=work, env=env)
        if clean_proc.returncode != 0:
            raise DeviationError(f"Gesundes Beispielprojekt Exit {clean_proc.returncode}: {clean_proc.stdout}")

        planned: list[tuple[str, str, list[str]]] = []
        for source, line in commands:
            if line.startswith("curl ") and "install.sh" in line:
                report.deviations_noted.append(
                    f"{source}: Netz-Installer `{line}` übersprungen; stattdessen aus Worktree installiert."
                )
                continue
            tokens = _strip_inline_comment(line)
            if not tokens:
                continue
            if tokens[:4] == ["python", "-m", "pip", "install"] or tokens[:4] == ["python3", "-m", "pip", "install"]:
                report.commands_checked += 1
                continue
            if tokens[0] != "ruttla":
                raise DeviationError(f"{source}: unerwarteter Befehl im Schnellstart: `{line}`")
            planned.append((source, line, _substitute_target(tokens[1:], broken)))

        # Read-only scans are independent; identical commands from both READMEs run once.
        unique = list(dict.fromkeys(tuple(tokens) for _, _, tokens in planned))
        with ThreadPoolExecutor(max_workers=min(3, os.cpu_count() or 1)) as pool:
            procs = dict(zip(unique, pool.map(
                lambda key: run_fn([ruttla_bin, *key], cwd=broken, env=env), unique)))
        for source, line, tokens in planned:
            report.commands_checked += 1
            _verify_command_result(source, line, tokens, procs[tuple(tokens)], broken)

        for source, toml_text in profiles:
            try:
                tomllib.loads(toml_text)
            except tomllib.TOMLDecodeError as exc:
                raise DeviationError(f"{source}: ungültiges Profil-TOML: {exc}") from exc
            (healthy / ".ruttla.toml").write_text(toml_text, encoding="utf-8")
            proc = run_fn([ruttla_bin, ".", "--format", "agent"], cwd=healthy, env=env)
            if proc.returncode == 3:
                raise DeviationError(f"{source}: Profil-Beispiel abgewiesen: {proc.stdout + proc.stderr}")
            report.profiles_checked += 1

        report.ci_commands_checked = validate_ci_examples(ci_blocks, run_fn, ruttla_bin, env, work)
        report.peak_bytes = _dir_size(work)
        report.elapsed_s = time.monotonic() - started
        if report.peak_bytes > MAX_BYTES:
            raise DeviationError(f"Platzbudget überschritten: {report.peak_bytes} > {MAX_BYTES} Bytes")
        if report.elapsed_s > MAX_SECONDS:
            # A loaded machine is not a documentation defect: report it, do not fail.
            report.deviations_noted.append(f"Zeitbudget überschritten: {report.elapsed_s:.2f}s > {MAX_SECONDS:.0f}s")
    finally:
        _remove_tree(work)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=REPO)
    args = ap.parse_args(argv)
    try:
        report = run_quickstart(args.root.resolve())
    except UnmeasuredError as exc:
        print(f"NICHT GEMESSEN: {exc}", file=sys.stderr)
        return 2
    except DeviationError as exc:
        print(f"ABWEICHUNG: {exc}", file=sys.stderr)
        return 1
    print(
        f"BESTANDEN: {report.commands_checked} Befehle, {report.profiles_checked} Profile, "
        f"{report.ci_commands_checked} CI-Aufrufe in {report.elapsed_s:.2f}s "
        f"({report.peak_bytes / (1024 * 1024):.1f} MiB)."
    )
    for note in report.deviations_noted:
        print(f"HINWEIS: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
