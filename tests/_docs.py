"""Doku gegen Code: gemeinsame Prüfer für test_docs_gate.py und test_agent_setup.py.

Jede Funktion nimmt Text und liefert Befunde (leere Liste = stimmt). Der Sollstand
kommt aus dem echten Parser (`contract()`), dem Quelltext und dem Dateibaum, nie aus
einer zweiten Liste. Zählwerte prüft gen_counts.py, docs/RULES.md gen_rule_docs.py.
"""

from __future__ import annotations

import functools
import os
import re
import shlex
import subprocess
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from _support import REPO
from test_cli_contract import contract

# `ruttla` als Befehl: nicht Teil eines Pfads/Namens (.ruttla/, ruttla-rule/1, /Ruttla/).
# `a|b` ohne Leerzeichen ist eine Alternative, ` | ` eine Pipe und beendet den Befehl.
COMMAND = re.compile(
    r"(?:(?<![\w/.-])ruttla|python3? (?:-m ruttla|master_gate\.py))(?=[ \t])"
    r"((?:[^\n`;|)&]|(?<=\S)\|(?=\S))*)")
_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
_FLAG = re.compile(r"(?<![\w-])--[a-z][\w-]*")
FOREIGN_TOOLS = ("git", "cargo")  # deren Schalter sind nicht unser Vertrag


def fragments(text: str) -> Iterator[tuple[str, str]]:
    """(Art, Inhalt): `code` = Inline-Code, `line` = Zeile eines Codeblocks, `prose` = Rest."""
    pos, prose = 0, []
    for span in _SPAN.finditer(text):
        prose.append(text[pos:span.start()])
        pos = span.end()
        ticks, body = span.groups()
        if len(ticks) >= 3 and "\n" in body:
            language, content = body.split("\n", 1)
            if language.strip() in ("text", "markdown"):  # Prompt mit eigenem Inline-Code
                yield from fragments(content)
            else:
                yield from (("line", line) for line in content.splitlines())
        else:
            yield "code", " ".join(body.split())
    prose.append(text[pos:])
    yield from (("prose", line) for line in " ".join(prose).splitlines())


def _split(command: str) -> list[str]:
    try:
        raw = shlex.split(command)
    except ValueError:
        raw = command.split()
    tokens = []
    for token in raw:
        if token.startswith("#"):
            break  # Kommentar in einem Codeblock
        if token.strip("[]"):
            tokens.append(token.strip("[],"))
    return tokens


def commands(text: str) -> list[list[str]]:
    found = []
    for kind, content in fragments(text):
        calls = [_split(m.group(1)) for m in COMMAND.finditer(content)]
        words = content.split()
        # Kurzform im Fließtext: `stats export`, `hub submit`
        if kind == "code" and not calls and len(words) > 1 \
                and _cli()["subcommands"].get(words[0], {}).get("commands"):
            calls = [_split(content)]
        found += calls
    return found


@functools.cache
def _cli() -> dict:
    return contract()


def _options(node: dict) -> dict[str, dict]:
    return {alias: spec for name, spec in node["options"].items()
            for alias in name.split("/") if alias.startswith("-")}


def _all_nodes() -> list[dict]:
    nodes = [_cli()["scan"], *_cli()["subcommands"].values()]
    return nodes + [sub for node in nodes for sub in node.get("commands", {}).values()]


def _check_options(tokens: list[str], nodes: list[dict], where: str) -> list[str]:
    errors = []
    for i, token in enumerate(tokens):
        if not token.startswith("--"):
            continue
        option, _, value = token.partition("=")
        value = value or (tokens[i + 1] if i + 1 < len(tokens) else "")
        specs = [found for node in nodes if (found := _options(node).get(option))]
        if not specs and option not in ("--help",):
            errors.append(f"{option} gibt es nicht in {where}")
            continue
        for part in value.split("|") if value and not value.startswith("-") else []:
            if specs and all(s["choices"] and part not in s["choices"] for s in specs):
                errors.append(f"{option} {part}: erlaubt sind nur {specs[0]['choices']}")
    return errors


def problems(tokens: list[str]) -> list[str]:
    """Leere Liste = Befehl, Unterbefehle, Schalter und feste Werte gibt es so in der CLI."""
    first = tokens[0] if tokens else ""
    if not re.fullmatch(r"[a-z]+", first):
        return _check_options(tokens, [_cli()["scan"]], "`ruttla`")
    node = _cli()["subcommands"].get(first)
    if node is None:
        return [f"`ruttla {first}` gibt es nicht"]
    subs = node.get("commands", {})
    if not subs:
        return _check_options(tokens, [node], f"`ruttla {first}`")
    if len(tokens) < 2 or tokens[1].startswith("-"):
        # `ruttla stats --period 7` ist `stats show`; andere Gruppen haben ohne Unterbefehl nichts.
        nodes = [node] + ([subs["show"]] if first == "stats" else [])
        return _check_options(tokens, nodes, f"`ruttla {first}`")
    errors = []
    for name in tokens[1].split("|"):
        errors += (_check_options(tokens, [subs[name]], f"`ruttla {first} {name}`") if name in subs
                   else [f"`ruttla {first} {name}` gibt es nicht"])
    return errors


def command_findings(text: str) -> list[str]:
    return [f"ruttla {' '.join(tokens)}: {error}"
            for tokens in commands(text) for error in problems(tokens)]


def loose_flags(text: str) -> list[tuple[str, list[str]]]:
    """Schalter außerhalb eines vollständigen Befehls: (`ruttla` oder `ruttla-engine`, Wörter)."""
    found = []
    for _, content in fragments(text):
        rest = COMMAND.sub(" ", content)
        words = rest.split()
        if _FLAG.search(rest) and words[0] not in FOREIGN_TOOLS:
            tool = "ruttla-engine" if "ruttla-engine" in rest else "ruttla"
            found.append((tool, [w.strip("[](),;:.") for w in words]))
    return found


def flag_findings(text: str) -> list[str]:
    engine = (REPO / "engine" / "src" / "main.rs").read_text(encoding="utf-8")
    errors = []
    for tool, words in loose_flags(text):
        if tool == "ruttla-engine":
            errors += [f"{w} gibt es nicht in `ruttla-engine`" for w in words
                       if _FLAG.fullmatch(w) and f'"{w}"' not in engine]
        else:
            errors += _check_options(words, _all_nodes(), "der CLI")
    return errors


# --- Exit-Codes -------------------------------------------------------------

EXIT_MEANING = {
    0: r"no blocking|clean|\bpass\b|accepted|healthy|grün|fehlerfrei",
    1: r"(?<!no )blocking|rejected|bypass|blockierend",
    2: r"unmeasured|nothing (was )?measured|no engine|nicht gemessen|ungemessen",
    3: r"error|Absturz|Laufzeitfehler",
}
_EXIT_FORMS = (
    re.compile(r"^\| *`?(?P<code>\d+)`? *\| *(?P<text>.+?) *\|$", re.M),            # Tabelle
    re.compile(r"^ {4,}(?P<code>\d+)  (?P<text>\S.+)$", re.M),                       # Liste im Prompt
    re.compile(r"(?P<code>\b\d+) = (?P<text>[^,.;)(]+)"),                            # 0 = pass, 1 = …
    re.compile(r"(?P<text>[^,.(`]+)\(`(?P<code>\d+)`\)"),                            # clean (`0`), …
)


def exit_codes(text: str) -> list[tuple[int, str]]:
    row = re.search(r"^\| Exit codes \| (.+?) \|", text, re.M)
    found = [(int(c), t) for c, t in re.findall(r"(\d+) ([^·]+)", row.group(1))] if row else []
    for form in _EXIT_FORMS:
        found += [(int(m["code"]), " ".join(m["text"].split())) for m in form.finditer(text)]
    return found


def exit_findings(text: str) -> list[str]:
    real = set(_cli()["exit_codes"].values())
    defined = exit_codes(text)
    errors = [f"Exit-Code {code} ist nicht erklärt" for code in sorted(real - {c for c, _ in defined})]
    for code, meaning in defined:
        if code not in real:
            errors.append(f"Exit-Code {code} gibt es nicht ({meaning})")
        elif not re.search(EXIT_MEANING[code], meaning, re.I):
            errors.append(f"Exit-Code {code} heißt nicht „{meaning}“")
    for code in re.findall(r"\bexit(?:[- ]codes?)?[ =](\d+)", text, re.I):
        if int(code) not in real:
            errors.append(f"Exit {code} gibt es nicht")
    return errors


# --- Dateien, Links, Formatnamen --------------------------------------------

_LINK = re.compile(r"\]\((?!https?:|mailto:)([^)#\s]*)(?:#([^)\s]+))?\)")
_FILE = re.compile(r"[\w./<>*-]*[\w>*-]\.(?:jsonl?|toml|md|py|rs|lock|ya?ml|sh|ps1|svg)")
_REPO_PATH = re.compile(r"(?<![\w./-])(?:src/ruttla|docs|schemas|scripts|engine|tests|\.github)/[\w./<>*-]*")
_FORMAT = re.compile(r"\bruttla-[a-z-]+/\d+\b")


@functools.cache
def _source() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / "src").rglob("*.py")))


@functools.cache
def _in_source(name: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", _source()) is not None


@functools.cache
def _anchors(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    slugs = {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
             for h in re.findall(r"^#+ (.+)$", text, re.M)}
    return slugs | set(re.findall(r'<a id="([^"]+)"', text))


@functools.cache
def _repo_files() -> set[str]:
    """Dateien und Ordner ohne ignorierte: eine lokale Build-Ausgabe belegt keine Doku."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    files = {f for f in listed.split("\0") if f}
    return files | {str(parent) for f in files for parent in PurePosixPath(f).parents}


def _exists(path: str, doc_dir: Path) -> bool:
    fixed = re.split(r"[^/]*[<*]", path, maxsplit=1)[0]  # bis zum ersten Platzhalter
    return any(os.path.relpath(base / fixed, REPO).replace(os.sep, "/") in _repo_files()
               for base in (REPO, doc_dir, REPO / "src" / "ruttla"))


def file_references(text: str) -> tuple[list[tuple[str, str]], set[str]]:
    paths = set()
    for kind, content in fragments(text):
        paths |= {p.rstrip(".") for p in _REPO_PATH.findall(content)}
        if kind == "code":  # Codeblöcke zeigen Beispieldateien des Nutzers
            paths |= {m for w in content.split()
                      if (m := w.strip("(),;:\"'[]")) and _FILE.fullmatch(m)}
    return _LINK.findall(text), paths


def file_findings(text: str, doc_dir: Path) -> list[str]:
    links, paths = file_references(text)
    errors = []
    for target, anchor in links:
        path = (doc_dir / target) if target else None
        if path and not _exists(target, doc_dir):
            errors.append(f"Link ins Leere: {target}")
        elif path and anchor and anchor not in _anchors(path):
            errors.append(f"Anker fehlt: {target}#{anchor}")
    for path in sorted(paths):
        name = path.rsplit("/", 1)[-1]
        if path.startswith("engine/target/") or re.fullmatch(r"[A-Z_]+\.json", path):
            continue  # Build-Ausgabe bzw. Platzhalter (CHECK_ID.json)
        if "*" in path and not _REPO_PATH.fullmatch(path):
            continue  # Beispielmuster für fremde Projekte (build/qa/report*.json)
        if _REPO_PATH.fullmatch(path):
            if not _exists(path, doc_dir):
                errors.append(f"Datei gibt es nicht: {path}")
        elif not _exists(path, doc_dir) and not _in_source(name):
            errors.append(f"Datei weder im Repo noch im Code: {path}")
    errors += [f"Formatname nicht im Code: {name}" for name in sorted(set(_FORMAT.findall(text)))
               if not _in_source(name)]
    return errors
