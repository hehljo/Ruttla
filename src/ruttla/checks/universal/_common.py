"""Universelle Checks — Grundsätze A–E aus CLAUDE.md, plattformunabhängig.

A · Branding ist NIE hardcoded
B · Labor-Modus: statisch auswertbares Flag
C · Kein sichtbarer Text im Code (Katalogpflicht)
D · Zustand getrennt vom Laufzeitkram
E · Veröffentlichtes Protokoll ist ein Vertrag

Dazu: Secrets, Gate-Hygiene (Pipe-Falle, tail vor $?), Existenz-vs-Wirkung.

Shared helpers and fixtures of this pack (not a rule module).
"""

from __future__ import annotations

import json
import os
import re

from ruttla.core import Context


SOURCE_EXTS = (
    ".swift", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".cs",
    ".gd", ".kt", ".java", ".go", ".rs", ".vue", ".svelte",
)
MARKUP_EXTS = (".html", ".xaml", ".xml", ".tscn", ".vue", ".svelte")


def _is_git_ignored(ctx: Context, rel: str) -> bool:
    """True, wenn .gitignore den Pfad erfasst. Konservativ: nur exakte Namen
    und Verzeichnispräfixe, keine volle Glob-Semantik."""
    gi = os.path.join(ctx.root, ".gitignore")
    if not os.path.isfile(gi):
        return False
    try:
        with open(gi, "r", encoding="utf-8", errors="replace") as fh:
            entries = [ln.strip() for ln in fh
                       if ln.strip() and not ln.strip().startswith(("#", "!"))]
    except OSError:
        return False
    base = os.path.basename(rel)
    for e in entries:
        e = e.strip("/")
        if e in (base, rel) or rel.startswith(e + "/"):
            return True
        if e.startswith("*") and base.endswith(e.lstrip("*")):
            return True
        if e.endswith("*") and base.startswith(e.rstrip("*")):
            return True
    return False


# ===========================================================================
# A · Branding
# ===========================================================================

def _is_app_plugin_manifest(text: str) -> bool:
    """package.json eines Capacitor- oder Cordova-Plugins?"""
    try:
        data = json.loads(text)
    except ValueError:
        return False
    if not isinstance(data, dict):
        return False
    cap = data.get("capacitor")
    return (isinstance(cap, dict) and any(k in cap for k in ("ios", "android"))) or isinstance(
        data.get("cordova"), dict)


# Generische Wörter taugen nicht als Markenanker.
_GENERIC = {
    "main", "test", "demo", "core", "util", "utils", "common", "shared",
    "client", "server", "front", "back", "site", "root", "base", "lib",
    "project", "sample", "template", "example", "index", "source",
    # Aus echten Projekten nachgetragen: package.json-Namen, die ein
    # Fachwort tragen statt einer Marke.
    "asset", "assets", "studio", "game", "games", "tool", "tools", "app",
    "apps", "web", "site", "data", "code", "next", "node", "view", "views",
    "page", "pages", "type", "types", "model", "models", "store", "state",
    "auth", "user", "users", "admin", "image", "images", "media", "file",
    "files", "text", "task", "tasks", "item", "items", "list", "form",
    "chat", "note", "notes", "docs", "build", "public", "static", "style",
    "shop", "monorepo", "workspace", "dashboard", "scanner", "frontend", "backend", "mobile", "native",
    "extension", "tests", "uitests", "widget", "runner", "website", "landing",
}


_JOINERS = {"and", "und", "&"}
# Dokumentation, Archiv und Tests sind keine ausgelieferte Oberfläche.
NON_PRODUCT_PATH = re.compile(r"(?:^|/)(?:docs?|archiv|archive|tests?|__tests__)/", re.IGNORECASE)


def brand_pattern(ctx: Context, brand: str) -> re.Pattern:
    """Muster für einen Kandidaten. Abgeleitete mehrteilige Namen stehen im Code auch
    zusammengeschrieben oder mit Bindestrich; Namen aus dem Profil gelten wörtlich."""
    if ctx.config.brand_names:
        body = re.escape(brand)
    else:
        body = r"[-_.\s]?".join(
            r"(?:&amp;|&|and|und)" if part.lower() in _JOINERS else re.escape(part)
            for part in brand.split(" "))
    return re.compile(r"\b" + body + r"\b", re.IGNORECASE)


def brand_ascii_fragment(ctx: Context, brand: str) -> str:
    """A literal required by brand_pattern, or empty when no shortcut is safe."""
    parts = (brand,) if ctx.config.brand_names else (
        part for part in brand.split(" ") if part.lower() not in _JOINERS
    )
    fragments = (word for part in parts for word in re.findall(r"[A-Za-z0-9]+", part))
    return max(fragments, key=len, default="").lower()


def _name_candidate(raw: str) -> str | None:
    """Ein abgeleiteter Projektname als EIN Kandidat.

    Belegt am 24.12.2026 (Stichprobe über rund 110 Repositories): einzeln gesucht, machten die
    Wörter eines mehrteiligen Namens („race", „hide", „social") jede gewöhnliche Verwendung zum
    Befund. Bleibt nach den Gattungswörtern genau ein Wort übrig, ist es die Marke; bei mehreren
    ist es erst die Folge der ersten beiden Wörter: „acme-race-ai-tools" heißt in der Anzeige
    meist nur „Acme Race".
    """
    parts = [p for p in re.split(r"[-_.\s]+", raw) if p]
    strong = [p for p in parts if len(p) >= 4 and p.isalpha() and p.lower() not in _GENERIC]
    if len(strong) <= 1:
        return strong[0] if strong else None
    while parts[-1].lower() in _GENERIC:
        parts.pop()
    while parts[0].lower() in _GENERIC:
        parts.pop(0)
    words = [i for i, part in enumerate(parts) if part.lower() not in _JOINERS]
    return " ".join(parts[:words[1] + 1])


def _brand_candidates(ctx: Context) -> list[str]:
    """Markennamen aus dem Profil, sonst aus Projektmetadaten abgeleitet."""
    if ctx.config.brand_names:
        return ctx.config.brand_names
    names: set[str] = set()
    manifests = sorted(ctx.files_named("package.json"), key=lambda sf: sf.rel.count("/"))
    for sf in manifests:
        # Unterpakete heißen nach ihrer Aufgabe („connector-gmail"). Trägt das Wurzelpaket
        # schon einen Namen, sind sie keine weitere Marke.
        if names and sf.rel.count("/") > manifests[0].rel.count("/"):
            break
        # Ein Plugin-Paket für die App (Capacitor/Cordova-Manifest) ist ein
        # Baustein, nicht das Produkt. Sein Name beschreibt die Funktion
        # („…-apple-sign-in") — als Marke gelesen, wurde jedes „Apple" im
        # Anmeldeknopf zum Befund (Merkma, 07.10.2026).
        if _is_app_plugin_manifest(sf.text):
            continue
        m = re.search(r'"name"\s*:\s*"([^"]+)"', sf.text)
        if m:
            if name := _name_candidate(m.group(1).split("/")[-1]):
                names.add(name)
    for sf in ctx.files_named("project.godot"):
        m = re.search(r'config/name\s*=\s*"([^"]+)"', sf.text)
        if m:
            if name := _name_candidate(m.group(1)):
                names.add(name)
    # Apple: der Anzeigename steht im Target-Build-Setting oder in der
    # Info.plist. PRODUCT_NAME ist meist "$(TARGET_NAME)" — eine Variable,
    # kein Name — und wird deshalb nur als wörtlicher Wert gelesen.
    apple_patterns = (
        r'INFOPLIST_KEY_CFBundleDisplayName\s*=\s*"?([^";$]+?)"?\s*;',
        r'PRODUCT_NAME\s*=\s*"?([^";$]+?)"?\s*;',
    )
    for sf in ctx.all_files():
        values: list[str] = []
        if sf.ext == ".pbxproj":
            for pat in apple_patterns:
                values += [m.group(1) for m in re.finditer(pat, sf.text)]
        elif sf.ext == ".plist":
            values += re.findall(
                r"<key>CFBundleDisplayName</key>\s*<string>([^<$]+)</string>", sf.text)
        for value in values:
            if name := _name_candidate(value):
                names.add(name)
    return sorted(names)
