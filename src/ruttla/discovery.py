"""Safe file inventory, comment stripping and self-description detection.

The scan target is untrusted data (docs/SECURITY_DESIGN.md): files are read,
never imported or executed; symlinks may not leave the scan root; an
unreadable input invalidates the whole run instead of being skipped.
"""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING

from .models import GateInputError
from .gitignore import git_ignored

if TYPE_CHECKING:  # pragma: no cover
    from .config import Config

DEFAULT_EXCLUDE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "DerivedData", ".build", "build",
    "dist", ".next", ".nuxt", "out", "venv", ".venv", "env", "__pycache__",
    ".godot", ".import", "Pods", "Carthage", ".gradle", "target", "bin", "obj",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "coverage", ".turbo",
    "vendor", ".terraform", ".cache", "Library", "Temp", "addons",
    ".qualitygate-work", ".temp", ".tmp", "tmp", ".svelte-kit", ".astro",
    ".parcel-cache", ".angular", "__snapshots__", "migrations_backup",
    ".vercel", ".netlify", ".supabase", "storybook-static", ".docusaurus",
    ".ruttla",
}

# Agent instruction files and gate profiles DESCRIBE rules by their role;
# otherwise documenting a failure raises the same alarm as the failure.
# README.md and CHANGELOG.md are deliberately NOT in this set any more
# (P02-T007): they are the target project's public documentation and the
# docs checks must be able to measure them. A Markdown file that documents
# rules marks itself with RULE_DOCS_MARKER instead (property, not basename).
AGENT_INSTRUCTION_FILES = {
    "CLAUDE.md", "AGENTS.md", "GEMINI.md", "HANDOVER.md",
    "ROADMAP.md", "MASTER_ROADMAP.md", ".qualitygate.toml", ".ruttla.toml",
}
# Legacy name kept for check modules and callers of the 0.x API.
DEFAULT_EXCLUDE_FILES = AGENT_INSTRUCTION_FILES

RULE_DOCS_MARKER = "<!-- ruttla:rule-docs -->"


def to_posix(rel: str) -> str:
    """Report paths always use '/' — on every OS (SARIF, --changed-only)."""
    return rel.replace(os.sep, "/") if os.sep != "/" else rel


@dataclass
class SourceFile:
    path: str          # absolut
    rel: str           # relativ zur Projektwurzel, immer mit '/'
    ext: str           # ".swift", kleingeschrieben
    _text: str | None = None
    _lines: list[str] | None = None
    _rule_definition: bool | None = None

    @property
    def text(self) -> str:
        if self._text is None:
            try:
                with open(self.path, "r", encoding="utf-8", errors="replace") as fh:
                    self._text = fh.read()
            except OSError as exc:
                raise GateInputError(
                    f"Eingabedatei nicht lesbar: {self.rel}: {exc}"
                ) from exc
        return self._text

    @property
    def lines(self) -> list[str]:
        if self._lines is None:
            self._lines = self.text.splitlines()
        return self._lines

    def line_of(self, offset: int) -> int:
        """1-basierte Zeilennummer zu einem Zeichen-Offset im Text."""
        return self.text.count("\n", 0, offset) + 1


@dataclass
class SkippedFile:
    rel: str
    reason: str        # "max_file_bytes"
    size: int

    def to_dict(self) -> dict:
        return {"file": self.rel, "reason": self.reason, "bytes": self.size}


@dataclass
class Coverage:
    """What the inventory did NOT hand to the checks, and why (FR-013)."""

    files_scanned: int = 0
    skipped: list[SkippedFile] = field(default_factory=list)
    excluded_agent_files: int = 0
    excluded_by_config: int = 0
    aliases_skipped: int = 0
    broken_symlinks: list[str] = field(default_factory=list)
    max_file_bytes: int = 0
    git_ignore_status: str = "disabled"
    excluded_by_gitignore: int = 0
    dirs_excluded_by_gitignore: int = 0

    def to_dict(self) -> dict:
        return {
            "files_scanned": self.files_scanned,
            "files_skipped": [s.to_dict() for s in self.skipped],
            "files_skipped_total": len(self.skipped),
            "files_excluded_agent_instructions": self.excluded_agent_files,
            "files_excluded_by_config": self.excluded_by_config,
            "files_skipped_symlink_alias": self.aliases_skipped,
            "files_skipped_broken_symlink": list(self.broken_symlinks),
            "max_file_bytes": self.max_file_bytes,
            "git_ignore_status": self.git_ignore_status,
            "files_excluded_by_gitignore": self.excluded_by_gitignore,
            "dirs_excluded_by_gitignore": self.dirs_excluded_by_gitignore,
        }


# Kommentar-Strippen: eine Mustersuche, die Kommentare mitliest, schlägt bei
# der Dokumentation eines Fehlers genauso an wie beim Fehler selbst.
_LINE_COMMENT = {
    ".swift": "//", ".ts": "//", ".tsx": "//", ".js": "//", ".jsx": "//",
    ".mjs": "//", ".cjs": "//", ".cs": "//", ".c": "//", ".h": "//",
    ".cpp": "//", ".hpp": "//", ".java": "//", ".kt": "//", ".go": "//",
    ".rs": "//", ".gd": "#", ".py": "#", ".ps1": "#", ".sh": "#", ".rb": "#", ".yaml": "#",
    ".yml": "#", ".toml": "#",
}
_BLOCK_COMMENTS = {
    ".swift": [("/*", "*/")], ".ts": [("/*", "*/")], ".tsx": [("/*", "*/")],
    ".js": [("/*", "*/")], ".jsx": [("/*", "*/")], ".mjs": [("/*", "*/")],
    ".cs": [("/*", "*/")], ".cpp": [("/*", "*/")], ".java": [("/*", "*/")],
    ".kt": [("/*", "*/")], ".go": [("/*", "*/")], ".rs": [("/*", "*/")],
    ".css": [("/*", "*/")], ".scss": [("/*", "*/")],
    ".html": [("<!--", "-->")], ".xml": [("<!--", "-->")],
    ".xaml": [("<!--", "-->")], ".vue": [("<!--", "-->"), ("/*", "*/")],
    ".svelte": [("<!--", "-->"), ("/*", "*/")],
    ".ps1": [("<#", "#>")],
}


@lru_cache(maxsize=None)  # run_checks leert den Speicher nach jedem Lauf.
def strip_comments(text: str, ext: str) -> str:
    """Ersetzt Kommentarinhalt durch Leerzeichen — Zeilennummern bleiben gültig.

    Bewusst konservativ: Zeichenketten werden respektiert, damit ein "//" in
    einer URL nicht den Rest der Zeile verschluckt.

    Zwischengespeichert: dutzende Checks fragen dieselbe Datei.
    """
    line_marker = _LINE_COMMENT.get(ext)
    blocks = _BLOCK_COMMENTS.get(ext, [])
    if not line_marker and not blocks:
        return text

    out = list(text)
    i = 0
    n = len(text)
    in_string: str | None = None
    while i < n:
        ch = text[i]
        if in_string:
            if ch == "\\" and in_string in "\"'`":
                i += 2
                continue
            if text.startswith(in_string, i):
                i += len(in_string)
                in_string = None
                continue
            i += 1
            continue
        # String-Beginn (nur für C-artige/Script-Sprachen sinnvoll)
        if ch in "\"'`" and ext not in (".html", ".xml", ".xaml"):
            in_string = ch
            i += 1
            continue
        # Blockkommentar
        matched_block = False
        for start, end in blocks:
            if text.startswith(start, i):
                stop = text.find(end, i + len(start))
                stop = n if stop == -1 else stop + len(end)
                for k in range(i, stop):
                    if out[k] != "\n":
                        out[k] = " "
                i = stop
                matched_block = True
                break
        if matched_block:
            continue
        # Zeilenkommentar
        if line_marker and text.startswith(line_marker, i):
            stop = text.find("\n", i)
            stop = n if stop == -1 else stop
            for k in range(i, stop):
                out[k] = " "
            i = stop
            continue
        i += 1
    return "".join(out)


# Eine Datei, die Prüfmuster oder Sabotage-Testdaten ENTHÄLT, verletzt die
# Regeln nicht — sie beschreibt sie. Ohne diese Ausnahme meldet das Gate seine
# eigenen Testfälle als Befunde, und jedes Projekt, das eigene Gates mitführt,
# bekommt dieselben falschen Treffer. Gemessen wird die Eigenschaft "diese
# Datei definiert Prüfungen", nicht ein Pfadname.
_SELF_DESCRIBING = re.compile(
    r"(?:^|\n)[ \t]*(?:@register\s*\(|SelfTestCase\s*\(|def\s+test_\w+|"
    r"class\s+Test\w+|describe\s*\(|it\s*\(\s*[\"']|"
    # node:assert-Harness mit Mutationen (belegt 23.10.2026, Warteheld test-native-setup.mjs).
    r"(?:await[ \t]+)?assert\.(?:rejects|throws)\s*\()"
    r"|" + re.escape(RULE_DOCS_MARKER)
)


def is_rule_definition_file(sf: SourceFile) -> bool:
    """True für Dateien, die Prüfregeln oder Testfälle definieren/dokumentieren."""
    # Jeder Check fragt das je Datei: einmal messen, nicht einmal je Check.
    if sf._rule_definition is None:
        sf._rule_definition = bool(_SELF_DESCRIBING.search(sf.text))
    return sf._rule_definition


def is_capacitor_copy(parent: str, name: str) -> bool:
    """Ist ``parent/name`` die Kopie, die `cap copy` in ein natives Projekt
    schreibt (ios/App/App/public, android/app/src/main/assets/public)?

    Erkannt an der Eigenschaft, nicht am Pfad: daneben liegt die von
    Capacitor erzeugte capacitor.config.json, darin cordova_plugins.js.
    Ein Web-Quellverzeichnis public/ neben der Projekt-Konfiguration trägt
    kein cordova_plugins.js. Belegt am 08.10.2026 (Merkma): ein Vollscan
    meldete jeden Web-Befund ein zweites Mal aus der Kopie, dazu den dort
    eingesetzten anon-Key als blockierenden Befund.
    Gleiche Regel in engine/src/inventory.rs (is_capacitor_copy)."""
    return (name == "public"
            and os.path.isfile(os.path.join(parent, "capacitor.config.json"))
            and os.path.isfile(os.path.join(parent, name, "cordova_plugins.js")))


def inventory(root: str, config: "Config", *, include_gitignored: bool = False
              ) -> tuple[list[SourceFile], Coverage]:
    """Walk ``root`` once; every file is either handed on or accounted for."""
    found: list[SourceFile] = []
    coverage = Coverage(max_file_bytes=config.max_file_bytes)
    exclude_dirs = DEFAULT_EXCLUDE_DIRS | set(config.exclude_dirs)
    root_real = os.path.realpath(root)
    aliases: list[tuple[str, str, str, str]] = []
    ignored = None if include_gitignored else git_ignored(root)
    if ignored is not None:
        coverage.git_ignore_status = ignored.status

    def keep_dir(dirpath: str, name: str) -> bool:
        if (name in exclude_dirs or name.endswith(".xcassets")
                or is_capacitor_copy(dirpath, name)):
            return False
        rel = to_posix(os.path.relpath(os.path.join(dirpath, name), root))
        if ignored is not None and rel in ignored.dirs:
            coverage.dirs_excluded_by_gitignore += 1
            return False
        return True

    def walk_error(exc: OSError) -> None:
        raise GateInputError(
            f"Eingabeverzeichnis nicht lesbar: {exc.filename or root}: {exc}"
        ) from exc

    def admit(full: str, rel: str, name: str) -> None:
        try:
            size = os.path.getsize(full)
            if size > config.max_file_bytes:
                # Not silent any more (P02-T008): reported as coverage
                # diagnostic in every output format.
                coverage.skipped.append(SkippedFile(rel, "max_file_bytes", size))
                return
            # Nicht erst hoffen, dass irgendein Check die Datei liest:
            # eine unlesbare Eingabe macht den gesamten Lauf ungültig.
            with open(full, "rb"):
                pass
        except OSError as exc:
            raise GateInputError(
                f"Eingabedatei nicht prüfbar: {rel}: {exc}"
            ) from exc
        found.append(SourceFile(
            path=full, rel=rel, ext=os.path.splitext(name)[1].lower()
        ))

    for dirpath, dirnames, filenames in os.walk(root, onerror=walk_error):
        # Deterministic order on every OS and file system (FR-012).
        dirnames[:] = sorted(
            d for d in dirnames
            if keep_dir(dirpath, d)
        )
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = to_posix(os.path.relpath(full, root))
            if name in AGENT_INSTRUCTION_FILES:
                coverage.excluded_agent_files += 1
                continue
            if any(fnmatch.fnmatch(rel, pat) for pat in config.exclude_globs):
                coverage.excluded_by_config += 1
                continue
            if ignored is not None and rel in ignored.files:
                coverage.excluded_by_gitignore += 1
                continue
            resolved = os.path.realpath(full)
            dangling = os.path.islink(full) and not os.path.exists(full)
            if dangling:
                # Windows: ntpath.realpath gibt bei einem Link ohne Ziel den
                # gespeicherten Zieltext zurück, ohne dessen Verzeichnis
                # aufzulösen (Kurzname RUNNER~1 statt Langname) — der Link läge
                # dann scheinbar außerhalb. Das Verzeichnis nachträglich
                # auflösen; auf POSIX ist es schon aufgelöst, also ohne Wirkung.
                resolved = os.path.join(os.path.realpath(os.path.dirname(resolved)),
                                        os.path.basename(resolved))
            try:
                inside = os.path.commonpath((root_real, resolved)) == root_real
            except ValueError:
                inside = False
            if not inside:
                raise GateInputError(
                    f"Eingabepfad verlässt die Prüfwurzel: {rel}"
                )
            if dangling:
                # Erst nach der Wurzelprüfung: ein Link nach außen bleibt ein Abbruch,
                # auch wenn sein Ziel fehlt. Ein Link ohne erreichbares Ziel (gelöscht, zyklisch) hat keinen
                # Inhalt — er ist eine Lücke, kein unlesbarer Inhalt. Früher
                # brach er den ganzen Lauf ab (P10-T001); jetzt steht er in der
                # Coverage, damit die Lücke sichtbar bleibt statt still zu fehlen.
                coverage.broken_symlinks.append(rel)
                continue
            if os.path.islink(full):
                # Ein Link auf eine Datei innerhalb der Wurzel ist ein Alias
                # (z. B. hostlose Testpakete, die echte Quellen verlinken). Doppelt
                # gelesen meldet er jeden Befund zweimal und sich selbst als Duplikat.
                aliases.append((full, rel, name, resolved))
                continue
            admit(full, rel, name)
    scanned = {os.path.realpath(sf.path) for sf in found}
    for full, rel, name, resolved in aliases:
        if resolved in scanned:
            coverage.aliases_skipped += 1
            continue
        # Ziel nicht selbst erfasst (ausgeschlossen oder ebenfalls nur Alias):
        # dann trägt der Alias den Inhalt in die Prüfung.
        admit(full, rel, name)
        scanned.add(resolved)
    coverage.files_scanned = len(found)
    return found, coverage
