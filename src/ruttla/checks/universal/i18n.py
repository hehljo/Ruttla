"""Universal: visible text lives in a catalog.

Split from the original checks/universal.py; background and
shared helpers in _common.py.
"""

from __future__ import annotations

import csv
import ast
import io
import json
import re

from ruttla.core import (
    CheckResult,
    Context,
    Finding,
    iter_matches,
    register,
    result_for,
    SelfTestCase,
    Severity,
    snippet,
    Status,
    strip_comments,
    unmeasured,
)

from ._common import MARKUP_EXTS, NON_PRODUCT_PATH, SOURCE_EXTS
from ruttla.guard import is_test_file
from ruttla.checks.godot._translation_references import (
    REFERENCE_SELF_TESTS, csv_translation_references,
)


_CATALOG_PATH = re.compile(
    r"(^|/)(locales?|locali[sz]ations?|i18n|lang|translations?|strings)(/|\.|$)", re.IGNORECASE)
# Apple-Stringskatalog: "schluessel" = "Wert"; — je Sprache in <lang>.lproj/.
_APPLE_STRINGS_KEY = re.compile(r'^[ \t]*"((?:[^"\\\n]|\\.)+)"\s*=\s*"', re.MULTILINE)


def _is_apple_catalog(sf) -> bool:
    return sf.ext == ".strings" and ".lproj/" in sf.rel


def _xcstrings_keys(sf) -> set[str]:
    """Schlüssel eines Xcode-String-Catalogs; ein beschädigter liefert keine."""
    try:
        strings = json.loads(sf.text).get("strings")
    except (ValueError, AttributeError):
        return set()
    return set(strings) if isinstance(strings, dict) else set()


def _catalog_files(ctx: Context) -> list:
    return [
        sf for sf in ctx.all_files()
        if (sf.ext in (".json", ".ts", ".js", ".csv", ".po")
            and _CATALOG_PATH.search(sf.rel))
        or _is_apple_catalog(sf)
    ]


def _apple_keys(sf) -> list[tuple[str, int]]:
    return [(m.group(1), sf.line_of(m.start()))
            for m in _APPLE_STRINGS_KEY.finditer(sf.text)]


# JSON-Katalog je Sprache: i18n/de.json, locales/pt-BR.json, public/locales/en/common.json
_JSON_LOCALE = re.compile(
    r"(?:^|/)(?P<root>(?:[^/]+/)*(?:i18n|locales?|lang|languages|translations?))/"
    r"(?P<locale>[a-z]{2}(?:[-_][A-Z]{2})?)(?P<rest>/[^/]+)?\.json$")


def _json_locale_keys(sf):
    """(Kataloggruppe, Sprache, Schlüssel) oder None; Schlüssel None = kein lesbares Textobjekt."""
    match = _JSON_LOCALE.search(sf.rel)
    if not match:
        return None
    group = f"{match['root']}/*{match['rest'] or ''}.json"

    def flat(value, prefix=""):
        for key, child in value.items():
            if isinstance(child, dict):
                yield from flat(child, f"{prefix}{key}.")
            else:
                yield prefix + key

    try:
        data = json.loads(sf.text)
    except ValueError:
        return group, match["locale"], None
    return group, match["locale"], dict.fromkeys(flat(data), 1) if isinstance(data, dict) else None


def _godot_csv_locales(sf):
    """Read Godot's key/locale CSV format without executing target code.

    Empty translations count as missing keys. Invalid tables remain
    unmeasured; an arbitrary CSV file is not a translation catalog.
    """
    reader = csv.reader(io.StringIO(sf.text.lstrip('\ufeff')), strict=True)
    try:
        header = next(reader, [])
        if not header or header[0].lower() not in ('keys', 'key'):
            return None
        locales = header[1:]
        if (not locales or len(set(locales)) != len(locales)
                or not all(re.fullmatch(r'[a-z]{2,3}(?:[_-][A-Za-z0-9]+)*', loc)
                           for loc in locales)):
            return {}, {}, True
        keys = {}
        tables = {loc: {} for loc in locales}
        for row in reader:
            if not row:
                continue
            if len(row) != len(header) or not row[0].strip() or row[0] in keys:
                return {}, {}, True
            keys[row[0]] = reader.line_num
            for loc, value in zip(locales, row[1:]):
                if value.strip():
                    tables[loc][row[0]] = reader.line_num
        return tables, keys, False
    except csv.Error:
        return {}, {}, True


_LOCALE_DECLARATION = re.compile(
    r"\b(?:export\s+)?const\s+([a-z]{2,3}(?:_[A-Za-z]{2,4})?)\s*"
    r"(?::[^=;{}]+)?=\s*")
_STATIC_KEY = re.compile(r"\s*([A-Za-z_$][\w$]*|'[^'\\]*'|\"[^\"\\]*\")\s*:")
# Values do not define catalogue keys. Accept plain templates and simple
# member substitutions without evaluating them; arbitrary expressions stay
# unsupported, as the string masker does not parse nested JS expressions.
_STATIC_TEMPLATE = (
    r"`(?:[^`\\$]|\\.|\$(?!\{)|"
    r"\$\{\s*[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*\s*\})*`"
)
_STATIC_VALUE = re.compile(
    rf"(?:{_STATIC_TEMPLATE}|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|"
    r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*|-?\d+(?:\.\d+)?)\s*", re.S)


def _literal_locale_keys(sf):
    """Read flat, static locale objects; never evaluate imported target code.

    Literal keys and string/scalar/member-reference values are supported,
    including template text with simple member-reference substitutions.
    Spreads, computed keys, nested objects and expressions remain unmeasured.
    Strings/comments cannot introduce declarations, braces or separators.
    """
    source = strip_comments(sf.text, sf.ext)
    masked = list(source)
    quote = None
    escaped = False
    for i, ch in enumerate(source):
        if quote:
            masked[i] = '\n' if ch == '\n' else ' '
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
            masked[i] = ' '
    haystack = ''.join(masked)
    locales = {}
    unsupported = False
    for declaration in _LOCALE_DECLARATION.finditer(haystack):
        if haystack[declaration.end():declaration.end() + 1] != '{':
            unsupported = True
            continue
        start = declaration.end() + 1
        depth = 1
        stop = start
        while stop < len(haystack) and depth:
            if haystack[stop] == '{':
                depth += 1
            elif haystack[stop] == '}':
                depth -= 1
            stop += 1
        if depth:
            unsupported = True
            continue
        end = stop - 1
        keys = {}
        field_start = start
        valid = not re.search(r'[{}\[\]()]', haystack[start:end])
        separators = [m.start() + start for m in re.finditer(',', haystack[start:end])]
        for field_end in [*separators, end]:
            field = source[field_start:field_end]
            if field.strip():
                key = _STATIC_KEY.match(field)
                if not key or not _STATIC_VALUE.fullmatch(field[key.end():].strip()):
                    valid = False
                    break
                name = key.group(1).strip("\"'")
                if name in keys:
                    valid = False
                    break
                keys[name] = sf.line_of(field_start + key.start(1))
            field_start = field_end + 1
        locale = declaration.group(1)
        if valid and locale not in locales:
            locales[locale] = keys
        else:
            unsupported = True
    return locales, unsupported


# ===========================================================================
# C · Textkatalog
# ===========================================================================

def _template_key_patterns(text: str) -> list[re.Pattern]:
    """Schlüssel, die zur Laufzeit zusammengesetzt werden: `app.sort${x}`.

    Aus jedem Template-String wird ein Muster für das letzte Segment gebaut —
    der Katalog kennt bei verschachteltem JSON nur das Blatt. Ein Muster
    ohne mindestens drei feste Zeichen im Blatt (`overview.${key}`) passt
    auf alles und wird verworfen; es würde jede Karteileiche freisprechen.
    """
    patterns: list[re.Pattern] = []
    for m in re.finditer(r"`([\w.]*\$\{[^`]*)`", text):
        body = m.group(1)
        parts = re.split(r"\$\{[^}]*\}", body)
        if any(not re.fullmatch(r"[\w.]*", part) for part in parts):
            continue
        leaf = "\x00".join(parts).rsplit(".", 1)[-1]
        if len(leaf.replace("\x00", "")) < 3:
            continue
        rx = r"\w*".join(re.escape(piece) for piece in leaf.split("\x00"))
        patterns.append(re.compile(rf"^{rx}$"))
    return patterns


def _full_key_patterns(text: str) -> list[re.Pattern]:
    """Zusammengesetzte Schlüssel, verglichen mit dem VOLLEN Katalogschlüssel.

    `"action.%s" % x`, `"PAGE_" + x`, `f"page.{x}"` und `idle.state.${x}`. Das feste
    Präfix muss auf '.' oder '_' enden und davor mindestens drei Zeichen tragen: am vollen
    Schlüssel verglichen spricht es nur seinen eigenen Namensraum frei.
    """
    prefix = r"([A-Za-z]\w{2,}(?:\.\w+)*[._]|[A-Za-z]\w+(?:\.\w+)*[._])"
    found = set(re.findall(rf"[\"'`]{prefix}(?:%[sd]|\$\{{|\{{)", text))
    found |= set(re.findall(rf"[\"']{prefix}[\"']\s*[+&]", text))
    return [re.compile(rf"^{re.escape(p)}[\w.]+$") for p in sorted(found) if len(p) > 3]


@register(
    "i18n.orphan_catalog_keys",
    "Katalogschlüssel, die niemand aufruft (Karteileichen)",
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz C — 'Ein halb gepflegter Katalog ist schlimmer als keiner'",
    self_tests=[
        SelfTestCase(
            name="Karteileiche im Katalog",
            files={"src/locales/de.json": '{"studio.save": "Speichern", "studio.veraltet": "Alt"}',
                   "src/App.tsx": 'export const A = () => <button>{t("studio.save")}</button>;\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="alle Schluessel benutzt",
            files={"src/locales/de.json": '{"studio.save": "Speichern"}',
                   "src/App.tsx": 'export const A = () => <button>{t("studio.save")}</button>;\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="zusammengesetzter Schluessel im Template-String",
            files={"src/locales/de.json":
                   '{"app": {"sortNewest": "Neueste", "sortName": "Name"},'
                   ' "overview": {"expiringHint": "Bald ab"}}',
                   "src/app.js": 'const a = t(`app.sort${v[0].toUpperCase()}${v.slice(1)}`);\n'
                                 'const b = t(`overview.${key}Hint`);\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Template deckt nur seinen eigenen Teil",
            files={"src/locales/de.json": '{"app": {"sortNewest": "Neueste", "statusOld": "Alt"}}',
                   "src/app.js": 'const a = t(`app.sort${v}`);\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Godot CSV Katalog mit Karteileiche",
            files={"localization/ui.csv": "keys,de,en\nUI_PLAY,Los,Play\nUI_OLD,Alt,Old\n",
                   "menu.gd": 'btn.text = tr("UI_PLAY")\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Godot CSV alle Schlüssel benutzt",
            files={"localization/ui.csv": "keys,de,en\nUI_PLAY,Los,Play\nUI_LVL,Wald,Forest\n",
                   "menu.gd": 'btn.text = tr("UI_PLAY")\n',
                   "level.tres": 'title_key = "UI_LVL"\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="zusammengesetzter Schluessel: Format, Verkettung, Template mit Namensraum",
            files={"src/locales/de.json": '{"action.aim": "Zielen", "PAGE_HOME": "Start", "idle.state.soft": "Ruhig"}',
                   "src/a.gd": 'label.text = tr("action.%s" % action)\nvar t = tr("PAGE_" + page)\n',
                   "src/b.ts": 'const c = t(`idle.state.${state}`);\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Pluralformen eines benutzten Schluessels",
            files={"src/locales/de.json": '{"daysAgo_one": "vor einem Tag", "daysAgo_other": "vor Tagen"}',
                   "src/a.ts": 'const a = t("daysAgo", { count });\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Pluralform ohne Aufruf bleibt Karteileiche",
            files={"src/locales/de.json": '{"daysAgo_one": "vor einem Tag"}',
                   "src/a.ts": 'const a = t("hoursAgo", { count });\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="fremder Namensraum spricht keine Karteileiche frei",
            files={"src/locales/de.json": '{"action.aim": "Zielen", "reaction.old": "Alt"}',
                   "src/a.gd": 'label.text = tr("action.%s" % action)\n'},
            expect=Status.FAIL,
            expect_finding_contains="reaction.old",
        ),
    ],
)
def check_orphan_keys(ctx: Context) -> CheckResult:
    """Misst die eine Richtung, die maschinell sicher geht: Schlüssel, die im
    Katalog stehen und nirgends aufgerufen werden.

    Die Gegenrichtung (Text im Anzeigepfad ohne Katalog) prüft
    `i18n.literal_in_markup` — beide Richtungen sind nötig, sonst ist ein
    falsch-positives Gate nicht ausgeschlossen.
    """
    title = "Katalogschlüssel, die niemand aufruft (Karteileichen)"
    catalogs = _catalog_files(ctx)
    if not catalogs:
        return unmeasured("i18n.orphan_catalog_keys", title,
                          "Kein Textkatalog gefunden (locales/, localization/, i18n/, strings.*).")

    keys: dict[str, tuple[str, int]] = {}
    for sf in catalogs:
        if _is_apple_catalog(sf):
            for key, line in _apple_keys(sf):
                keys.setdefault(key, (sf.rel, line))
            continue
        if sf.ext == ".csv":
            parsed = _godot_csv_locales(sf)
            if parsed and not parsed[2]:
                for key, line in parsed[1].items():
                    keys.setdefault(key, (sf.rel, line))
            continue
        if sf.ext == ".json":
            # Ein einzeiliges JSON hat alle Schlüssel in EINER Zeile — eine
            # zeilenweise Suche findet dort höchstens den ersten. Über den
            # ganzen Text suchen und die Zeile aus dem Offset ableiten.
            for m in re.finditer(r'["\']([A-Za-z][\w.]{2,})["\']\s*:\s*["\']',
                                 sf.text):
                keys.setdefault(m.group(1), (sf.rel, sf.line_of(m.start())))
            continue
        for idx, raw in enumerate(sf.lines, start=1):
            m = re.match(r'^\s*["\']?([A-Za-z][\w.]{2,})["\']?\s*:\s*["\']', raw)
            if m:
                keys.setdefault(m.group(1), (sf.rel, idx))
    if not keys:
        return unmeasured("i18n.orphan_catalog_keys", title,
                          f"{len(catalogs)} Katalogdatei(en) gefunden, aber keine "
                          "Schlüssel im erwarteten Format erkannt.")

    catalog_paths = {sf.path for sf in catalogs}
    consumers = "\n".join(
        sf.text for sf in ctx.files(*SOURCE_EXTS, *MARKUP_EXTS, ".json", ".cfg", ".tres")
        if sf.path not in catalog_paths
    )
    templates = _template_key_patterns(consumers)
    full_patterns = _full_key_patterns(consumers)
    findings: list[Finding] = []
    for key, (rel, line) in sorted(keys.items()):
        leaf = key.split(".")[-1]
        if key in consumers or (len(leaf) > 3 and leaf in consumers):
            continue
        # Pluralformen ruft die Bibliothek selbst auf: t("daysAgo", {count}) liest daysAgo_other.
        singular = re.sub(r"_(?:zero|one|two|few|many|other)$", "", key)
        if singular != key and re.search(rf"[\"'`.]{re.escape(singular)}[\"'`]", consumers):
            continue
        if any(rx.match(leaf) for rx in templates) or any(rx.match(key) for rx in full_patterns):
            continue
        findings.append(Finding(
            check_id="i18n.orphan_catalog_keys",
            severity=Severity.WARNING,
            message=f"Katalogschlüssel '{key}' wird nirgends aufgerufen.",
            file=rel, line=line,
            fix="Schlüssel löschen oder die Verwendungsstelle nachziehen. Ein "
                "Katalog mit Karteileichen sieht aus wie eine Quelle und ist keine.",
            guideline="CLAUDE.md § Grundsatz C",
        ))
    return result_for("i18n.orphan_catalog_keys", title, findings, len(keys),
                      "Katalogschlüssel")


@register(
    "i18n.literal_in_markup",
    "Sichtbarer Text steht fest im Markup statt im Katalog",
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz C",
    self_tests=[
        SelfTestCase(
            name="Literal im JSX",
            files={
                "src/locales/de.json": '{"studio.title": "Studio"}',
                "src/App.tsx": 'export const A = () => <button>Jetzt alle Figuren speichern</button>;\n',
            },
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Aus dem Katalog bezogen",
            files={
                "src/locales/de.json": '{"studio.save": "Speichern"}',
                "src/App.tsx": 'export const A = () => <button>{t("studio.save")}</button>;\n',
            },
            expect=Status.PASS,
        ),        SelfTestCase(
            name="SwiftUI-Literal ohne Katalogschluessel",
            files={
                "App/en.lproj/Localizable.strings": '"tab.home" = "Home";\n',
                "App/HomeView.swift": 'struct H: View { var body: some View { Text("Continue watching now") } }\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="Continue watching",
        ),
        SelfTestCase(
            name="SwiftUI-Schluessel, Kuerzel, verbatim und Preview",
            files={
                "App/en.lproj/Localizable.strings": '"tab.home" = "Home";\n',
                "App/HomeView.swift": 'struct H: View { var body: some View { VStack {\n'
                    '  Text("tab.home"); Text("HDR"); Text(verbatim: "Plex Media Server")\n'
                    '  Text(L10n.home); Text("\\(count) items") } } }\n'
                    '#Preview { Text("Preview only text") }\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Text in Dokumentation ist keine Oberflaeche",
            files={"src/locales/de.json": '{"studio.save": "Speichern"}',
                   "docs/plan.html": "<p>Galerie, ältestes Bild</p>\n",
                   "src/App.tsx": 'export const A = () => <b>{t("studio.save")}</b>;\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="SwiftUI-Schluessel aus dem Xcode-String-Catalog",
            files={"App/Localizable.xcstrings": '{"sourceLanguage": "en", "strings": {"capture.title": {}}}',
                   "App/A.swift": 'struct A: View { var body: some View { Text("capture.title") } }\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="SwiftUI-Text fehlt im Xcode-String-Catalog",
            files={"App/Localizable.xcstrings": '{"sourceLanguage": "en", "strings": {"capture.title": {}}}',
                   "App/A.swift": 'struct A: View { var body: some View { Text("Move closer now") } }\n'},
            expect=Status.FAIL,
        ),
    ],
)
def check_literal_text(ctx: Context) -> CheckResult:
    """Die Gegenrichtung zu `i18n.orphan_catalog_keys`.

    Läuft NUR, wenn ein Katalog existiert — sonst wäre in einem Projekt ohne
    i18n jede Zeile rot, und ein Gate, das beim ersten Lauf über funktionierende
    Dinge rot wird, ist die Bauform-Falle.
    """
    title = "Sichtbarer Text steht fest im Markup statt im Katalog"
    has_catalog = any(_CATALOG_PATH.search(sf.rel) or _is_apple_catalog(sf)
                      or sf.ext == ".xcstrings" for sf in ctx.all_files())
    if not has_catalog:
        return unmeasured(
            "i18n.literal_in_markup", title,
            "Kein Textkatalog im Projekt — die Katalogpflicht ist hier nicht "
            "etabliert. Grundsatz C verlangt einen, auch einsprachig.",
        )

    # Anzeigetext zwischen Tags. Bewusst konservativ: mindestens zwei Wörter,
    # Buchstaben, kein reines Symbol/Zahl — sonst trifft es Icons und Zähler.
    jsx_text = re.compile(r">\s*([A-ZÄÖÜ][^<>{}\n]{6,120}?)\s*<")
    findings: list[Finding] = []
    units = 0
    for sf in ctx.files(".tsx", ".jsx", ".vue", ".svelte", ".html"):
        if (re.search(r"(^|/)(locales?|locali[sz]ations?|i18n|lang|translations?)(/|$)", sf.rel, re.IGNORECASE)
                or NON_PRODUCT_PATH.search(sf.rel)):
            continue
        units += 1
        body = strip_comments(sf.text, sf.ext)
        for m in jsx_text.finditer(body):
            text = m.group(1).strip()
            if len(text.split()) < 2:
                continue
            if not re.search(r"[A-Za-zÄÖÜäöüß]{3,}", text):
                continue
            # Interpolation/Ausdruck → kommt vermutlich aus dem Katalog
            if "{" in text or "}" in text:
                continue
            line_no = body.count("\n", 0, m.start()) + 1
            findings.append(Finding(
                check_id="i18n.literal_in_markup",
                severity=Severity.WARNING,
                message=f"Sichtbarer Text im Markup: \"{snippet(text, 60)}\"",
                file=sf.rel, line=line_no, evidence=snippet(text),
                fix="In den Textkatalog verschieben und über den Schlüssel "
                    "beziehen. Marke/Zahlen als Platzhalter {brand}, {count}.",
                guideline="CLAUDE.md § Grundsatz C",
            ))

    # SwiftUI: ein String-Literal in Text/Button/Label/... ist ein
    # LocalizedStringKey. Er kommt nur dann aus dem Katalog, wenn der Katalog
    # genau diesen Schlüssel kennt — sonst zeigt die App das Literal selbst.
    apple_keys = {key for sf in ctx.all_files() if _is_apple_catalog(sf)
                  for key, _ in _apple_keys(sf)}
    apple_keys.update(*(_xcstrings_keys(sf) for sf in ctx.all_files() if sf.ext == ".xcstrings"))
    swift_ui = re.compile(
        r"(?:\b(?:Text|Button|Label|Toggle|Section|Picker|TextField|SecureField"
        r"|Link|Menu|LabeledContent)|\.(?:navigationTitle|alert|confirmationDialog"
        r"|help|accessibilityLabel|accessibilityHint))"
        r'\s*\(\s*"((?:[^"\\\n]|\\.)*)"')
    for sf in ctx.files(".swift"):
        units += 1
        body = strip_comments(sf.text, sf.ext)
        # Vorschauen sind Entwicklerfläche, keine ausgelieferte Oberfläche.
        preview = re.search(r"^[ \t]*#Preview\b|PreviewProvider\b", body, re.MULTILINE)
        end = preview.start() if preview else len(body)
        for m in swift_ui.finditer(body, 0, end):
            text = m.group(1)
            if text in apple_keys or "\\(" in text:
                continue
            words = re.findall(r"[A-Za-zÄÖÜäöüß]{2,}", text)
            if not words:
                continue
            # Ein einzelnes Kürzel (HDR, 4K, OK) ist kein Satz; ein einzelnes
            # Wort mit Kleinbuchstaben ("Settings") dagegen schon.
            if len(words) < 2 and (len(words[0]) < 4 or words[0].isupper()):
                continue
            line_no = body.count("\n", 0, m.start()) + 1
            findings.append(Finding(
                check_id="i18n.literal_in_markup",
                severity=Severity.WARNING,
                message=f"SwiftUI-Literal ohne Katalogschlüssel: \"{snippet(text, 60)}\"",
                file=sf.rel, line=line_no, evidence=snippet(text),
                fix="Schlüssel im Stringskatalog anlegen und über die "
                    "Katalogschicht beziehen; bewusst unübersetzte Werte als "
                    "Text(verbatim:) kennzeichnen.",
                guideline="CLAUDE.md § Grundsatz C",
            ))
    return result_for("i18n.literal_in_markup", title, findings, units)


# SQL-Bruchstücke in Großschreibung sind Programmtext.
_SQL_FRAGMENT = re.compile(
    r"\s*(?:SELECT|INSERT INTO|UPDATE|DELETE FROM|FROM|WHERE|AND|OR|ORDER BY|GROUP BY|VALUES|SET|(?:LEFT |INNER )?JOIN|LIMIT)\s")


@register(
    "i18n.string_concatenation",
    "Sichtbarer Text wird zusammengeklebt statt über Platzhalter gebildet",
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz C — 'Nie Zeichenketten zusammenkleben'",
    self_tests=[
        SelfTestCase(
            name="Text zusammengeklebt",
            files={"src/a.ts": 'const msg = "Es wurden " + count + " Eintraege gespeichert";\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Platzhalter",
            files={"src/a.ts": 'const msg = t("items.saved", { count });\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            # Belegt 2026-09-28: der Code ZWISCHEN zwei Literalen
            # (", phone: ") las sich als Literal, das '+' gehörte zur
            # Telefonnummer im nächsten String.
            name="gesund: '+' am Anfang eines Folge-Literals",
            files={"src/a.ts": 'const c = { email: "a@example.com", phone: "+49 1" };\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: langes Datenliteral ohne Verkettung",
            files={"src/a.ts": 'const icon = "data:image/png;base64,' + 'A' * 6000 + '";\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="defekt: Text nach langem Datenliteral",
            files={"src/a.ts": 'const icon = "data:image/png;base64,' + 'A' * 6000
                   + '";\nconst msg = "Es wurden " + count;\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="defekt: Textliteral mit escaped Quotes",
            files={"src/a.ts": 'const msg = "Es wurden \\"neue\\" " + count;\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(name="gesund: Test, Werkzeugskript und SQL", files={
            "tests/menu.gd": 'check(ok, "menu fits " + context)\n',
            "tools/release.py": 'problems.append("weicht ab: " + name)\n',
            "src/api.ts": 'headers["Authorization"] = "Bearer " + token;\n',
            "src/db.cs": 'sql += " WHERE " + field;\n'}, expect=Status.PASS),
        SelfTestCase(name="defekt: Text im Produktpfad neben Werkzeugskript", files={
            "tools/release.py": 'problems.append("weicht ab: " + name)\n',
            "src/toolbar.py": 'label.text = "Where is " + name\n'}, expect=Status.FAIL),
        SelfTestCase(name="gesund: Godot JavaScript-Datenzuweisung", files={
            "src/probe.gd": 'extends Node\nfunc report(state):\n\tJavaScriptBridge.eval("window.__layout = " + JSON.stringify(state), true)\n'}, expect=Status.PASS),
        SelfTestCase(name="defekt: Bridge-Aufruf verdeckt keinen UI-Text", files={
            "src/probe.gd": 'extends Node\nfunc report(count):\n\tlabel.text = "Es sind " + str(count); JavaScriptBridge.eval("window.__count = " + str(count), true)\n'}, expect=Status.FAIL),
        # Belegt 2026-10-13 (Brauhaus build_ios.py): eine Build-Einstellung
        # "CURRENT_PROJECT_VERSION = " + nummer ist Konfigurationssyntax.
        SelfTestCase(name="gesund: Konfigurationsschlüssel als Präfix", files={
            "src/b.py": 'line = "CURRENT_PROJECT_VERSION = " + number + ";"\n'}, expect=Status.PASS),
        SelfTestCase(name="defekt: Wort mit Gleichheitszeichen bleibt Anzeigetext", files={
            "src/b.py": 'label = "Neue Version = " + number\n'}, expect=Status.FAIL),
        SelfTestCase(name="defekt: Schlüsselpräfix verdeckt keinen Anzeigetext", files={
            "src/b.py": 'line = "BUILD_NUMBER = " + n; label = "Bitte warten " + name\n'}, expect=Status.FAIL),
        # Belegt 2026-10-13 (Brauhaus wonky_figur.gd): Godot-Entwicklerausgaben.
        SelfTestCase(name="gesund: Godot push_warning ist Entwicklertext", files={
            "src/a.gd": 'func f(basis):\n\tpush_warning("Clip nicht gefunden: " + basis)\n'}, expect=Status.PASS),
        SelfTestCase(name="defekt: push_warning verdeckt keinen Anzeigetext", files={
            "src/a.gd": 'func f(n):\n\tpush_warning("Clip fehlt: " + n); label.text = "Es sind noch " + str(n)\n'}, expect=Status.FAIL),
        SelfTestCase(name="gesund: Python-Bootstrap enthält Programmstatements", files={
            "src/probe.py": 'bootstrap = "root.mkdir(parents=True); " + suffix\n'}, expect=Status.PASS),
        SelfTestCase(name="defekt: Programmstatement verdeckt keinen Anzeigetext", files={
            "src/probe.py": 'bootstrap = "root.mkdir(parents=True); " + suffix; text = "Bitte warten " + name\n'}, expect=Status.FAIL),
        SelfTestCase(
            name="gesund: Bibliothek, Bytes und Prüfskript",
            files={"src/row.js": "row.append(el('span', 'indicator ' + state));\n",
                   "webroot/vue.js": "/*!\n * Vue.js v2.6\n */\nwarn('Invalid prop type ' + name);\nvar t = 'Hello dear ' + n;\n",
                   "pdf.py": "head = b'<< /Length ' + size\n",
                   "verify_ui.py": "fails.append('Anzeige ist falsch: ' + text)\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_string_concat(ctx: Context) -> CheckResult:
    title = "Sichtbarer Text wird zusammengeklebt statt über Platzhalter gebildet"
    # Erst vollständige Literale mit disjunkten Escape-/Zeichenalternativen
    # lesen. Die alte Regex verteilte lange Buchstabenfolgen auf drei
    # überlappende Quantifizierer und hing schon an einem 6-KB-Datenliteral.
    pat = re.compile(
        r'"(?:\\.|[^"\\])*"'
        r"|'(?:\\.|[^'\\])*'"
    )
    letters = re.compile(r'[A-Za-zÄÖÜäöüß]{3,}')
    suffix = re.compile(r'\s*\+\s*\w')
    findings: list[Finding] = []
    units = 0
    for sf in ctx.files(*SOURCE_EXTS):
        # Tests und Werkzeugskripte zeigen keinem Nutzer Text.
        if is_test_file(sf.rel) or re.search(r"(?:^|/)(?:scripts|tools)/.*\.(?:py|[mc]?js)$", sf.rel):
            continue
        # Mitgelieferte Bibliotheken: minimiert oder mit Lizenzkopf.
        if (".min." in sf.rel or re.search(r"/\*!|@license\b", sf.text[:400])
                or NON_PRODUCT_PATH.search(sf.rel) or re.search(r"(?i)(?:^|/)(?:vendor|third_party)/", sf.rel)):
            continue
        units += 1
        haystack = strip_comments(sf.text, sf.ext)
        for line_no, m, raw in iter_matches(sf, pat):
            content = m.group()[1:-1]
            if not content or not content[-1].isspace() or not letters.search(content):
                continue
            if not suffix.match(haystack, m.end()):
                continue
            if _SQL_FRAGMENT.match(content) or content in ("Basic ", "Bearer "):
                continue
            prefix = haystack[haystack.rfind("\n", 0, m.start()) + 1:m.start()]
            if sf.ext == ".py" and content.rstrip().endswith(";"):
                try:
                    statements = ast.parse(content.strip()).body
                except SyntaxError:
                    statements = []
                if statements and all(
                    isinstance(node, (ast.Assign, ast.Import, ast.ImportFrom))
                    or (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call))
                    for node in statements
                ):
                    continue  # Parsed program syntax, never executed here.
            if (sf.ext == ".gd" and re.search(r"JavaScriptBridge\.eval\(\s*$", prefix)
                    and re.fullmatch(r"window\.[A-Za-z_$][\w$]*\s*=\s*", content)):
                continue  # A JS assignment prefix is program syntax, not UI text.
            # Bytes sind ein Dateiformat, ein einzelnes Kleinwort ist Befehl oder CSS-Klasse („sleep ").
            if (sf.ext == ".py" and re.search(r"\b[bB]$", prefix)) or re.fullmatch(r"[a-z]+\s", content):
                continue
            if re.search(r"\b(?:fails?|failures|errors|fehler)\.(?:append|push)\(\s*$|\brequire\([^\n]*$", prefix):
                continue  # Meldung eines Prüfskripts
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\s*=\s*", content):
                continue  # snake/SCREAMING_SNAKE-Schlüssel mit '=': Konfigurations-, kein Anzeigetext.
            if sf.ext == ".gd" and re.search(r"\b(?:push_warning|push_error|printerr|prints|printt)\(\s*$", prefix):
                continue  # Godot-Entwicklerausgabe; geprüft an der Fundstelle, nicht an der Zeile.
            if re.search(r"(console\.|print\(|log\w*\(|\blog\.\w+\(|logger|throw |Error\(|assert)", raw, re.I):
                continue  # Entwicklertext, gehört nicht in den Katalog
            findings.append(Finding(
                check_id="i18n.string_concatenation",
                severity=Severity.WARNING,
                message="Anzeigetext wird per '+' zusammengesetzt.",
                file=sf.rel, line=line_no, evidence=snippet(raw),
                fix="Platzhalter im Katalog nutzen ({name}, {count}) — die "
                    "Wortstellung ist sprachabhängig.",
                guideline="CLAUDE.md § Grundsatz C",
            ))
    return result_for("i18n.string_concatenation", title, findings, units)


@register(
    "i18n.catalog_key_parity",
    "Sprachkataloge sind unvollständig oder Textschlüssel fehlen",
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz C — 'Fehlender Schlüssel ist sichtbar, nicht still leer'",
    self_tests=[
        SelfTestCase(
            name="Schluessel fehlt in einer Sprache",
            files={
                "App/en.lproj/Localizable.strings": '"tab.home" = "Home";\n"tab.search" = "Search";\n',
                "App/de.lproj/Localizable.strings": '"tab.home" = "Start";\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="tab.search",
        ),
        SelfTestCase(
            name="alle Sprachen deckungsgleich",
            files={
                "App/en.lproj/Localizable.strings": '"tab.home" = "Home";\n',
                "App/de.lproj/Localizable.strings": '/* Start */\n"tab.home" = "Start";\n',
                "App/de.lproj/InfoPlist.strings": '"CFBundleDisplayName" = "Acme";\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Zwei Apps mit gleichnamigem Apple-Katalog sind getrennt",
            files={"One/de.lproj/Localizable.strings": '"a" = "A";\n', "One/en.lproj/Localizable.strings": '"a" = "A";\n',
                   "Two/de.lproj/Localizable.strings": '"b" = "B";\n', "Two/en.lproj/Localizable.strings": '"b" = "B";\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="JSON je Sprache: Schluessel fehlt",
            files={"web/i18n/de.json": '{"start": "Los", "end": "Fertig"}', "web/i18n/en.json": '{"start": "Go"}'},
            expect=Status.FAIL,
            expect_finding_contains="end",
        ),
        SelfTestCase(
            name="JSON je Sprache deckungsgleich, verschachtelt",
            files={"public/locales/de/ui.json": '{"tab": {"home": "Start"}}', "public/locales/en/ui.json": '{"tab": {"home": "Home"}}'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="JSON nur eine Sprache ist nicht gemessen",
            files={"web/i18n/de.json": '{"start": "Los"}', "data/de.json": '{"x": 1}'},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="JSON beschaedigt behauptet keine Gleichheit",
            files={"i18n/de.json": '{"a": "x"}', "i18n/en.json": '{"a": "x"}', "i18n/fr.json": '{"a": '},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="TS literal locale dictionaries with central brand",
            files={"src/i18n.ts": "export const de = {brand: BRAND.name, start: 'Los'} as const;\n"
                   "export const en: Record<keyof typeof de, string> = {brand: BRAND.name, start: 'Go'};"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="TS locale key removed",
            files={"src/i18n.ts": "const de = {start: 'Los', finish: 'Fertig'};\n"
                   "const en: Record<keyof typeof de, string> = {start: 'Go'};"},
            expect=Status.FAIL,
            expect_finding_contains="finish",
        ),
        SelfTestCase(
            name="healthy template values with central brand and punctuation",
            files={"src/i18n.ts": "const de = {welcome: `Hallo, ${BRAND.name}. {Text} // ok`, end: 'Ende'};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}. {Text} // ok`, end: 'End'};"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="healthy plain template with escaped backtick and dollar",
            files={"src/i18n.ts": "const de = {note: `Preis $5, \\`Text\\`, \\${name}`};\n"
                   "const en = {note: `Price $5, \\`text\\`, \\${name}`};"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="missing key after a brand template is detected",
            files={"src/i18n.ts": "const de = {welcome: `Hallo, ${BRAND.name}`, end: 'Ende'};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}`};"},
            expect=Status.FAIL,
            expect_finding_contains="end",
        ),
        SelfTestCase(
            name="extra key after a brand template is detected",
            files={"src/i18n.ts": "const de = {welcome: `Hallo, ${BRAND.name}`};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}`, end: 'End'};"},
            expect=Status.FAIL,
            expect_finding_contains="end",
        ),
        SelfTestCase(
            name="template interpolation call remains unmeasured",
            files={"src/i18n.ts": "const de = {welcome: `Hallo, ${getName()}`};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}`};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="template does not hide a spread",
            files={"src/i18n.ts": "const de = {welcome: `Hallo, ${BRAND.name}`, ...extra};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}`};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="template does not hide computed keys",
            files={"src/i18n.ts": "const de = {[key]: `Hallo, ${BRAND.name}`};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}`};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="nested template expression remains unmeasured",
            files={"src/i18n.ts": "const de = {welcome: `Hallo, ${`nested`}`};\n"
                   "const en = {welcome: `Hello, ${BRAND.name}`};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="JS quoted keys comments and punctuation in values",
            files={"src/locales.js": "const de = {/* note */ 'tab.home': 'Start: {a,b}', link: 'https://example.org'};\n"
                   "const en = {'tab.home': 'Home: {a,b}', link: 'https://example.org'};"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="JS extra key in English",
            files={"src/lang.js": "const de = {start: 'Los'}; const en = {start: 'Go', finish: 'Done'};"},
            expect=Status.FAIL,
            expect_finding_contains="finish",
        ),
        SelfTestCase(
            name="single TS locale is unmeasured",
            files={"src/i18n.ts": "const de = {start: 'Los'};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="spread cannot claim parity",
            files={"src/i18n.ts": "const de = {start: 'Los', ...extra}; const en = {start: 'Go'};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="computed keys cannot claim parity",
            files={"src/i18n.ts": "const de = {[key]: 'Los'}; const en = {start: 'Go'};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="declaration inside text does not create a locale",
            files={"src/i18n.ts": "const de = {start: 'const en = {finish: 1}'};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="nested locale remains unmeasured",
            files={"src/i18n.ts": "const de = {tab: {home: 'Start'}}; const en = {tab: {home: 'Home'}};"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="dynamic third locale prevents false pass",
            files={"src/i18n.ts": "const de = {start: 'Los'}; const en = {start: 'Go'}; const fr = buildLocale();"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="escaped quote does not end the string",
            files={"src/i18n.js": "const de = {start: 'Los', note: 'Don\\'t, {split}'}; "
                   "const en = {start: 'Go', note: 'Don\\'t, {split}'};"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="independent catalogs do not share keys",
            files={"src/i18n.ts": "const de = {start: 'Los'}; const en = {start: 'Go'};",
                   "src/lang.js": "const de = {finish: 'Fertig'}; const en = {finish: 'Done'};"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Godot CSV quoted commas multiline and regional locale",
            files={"localization/ui.csv": '\ufeffkeys,de,en_US\nUI_START,"Los, jetzt","Go, now"\nUI_END,"Fertig\n!",Done\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Godot CSV empty English translation",
            files={"localization/ui.csv": 'keys,de,en\nUI_START,Los,\n'},
            expect=Status.FAIL,
            expect_finding_contains="UI_START",
        ),
        SelfTestCase(
            name="Godot CSV all locales empty",
            files={"ui.csv": 'keys,de,en\nUI_START, ,\n'},
            expect=Status.FAIL,
            expect_finding_contains="UI_START",
        ),
        *[SelfTestCase(name="Godot CSV " + name,
                      files={"ui.csv": content}, expect=Status.UNMEASURED)
          for name, content in [
              ("single language", 'keys,de\nUI_START,Los\n'),
              ("duplicate key", 'keys,de,en\nUI_START,Los,Go\nUI_START,Los,Go\n'),
              ("duplicate locale", 'keys,de,de\nUI_START,Los,Los\n'),
              ("short row", 'keys,de,en\nUI_START,Los\n'),
              ("extra column", 'keys,de,en\nUI_START,Los,Go,Extra\n'),
              ("invalid quoting", 'keys,de,en\nUI_START,"Los,Go\n'),
              ("unrelated data", 'id,name,amount\n1,item,2\n'),
          ]],
        *REFERENCE_SELF_TESTS,
    ],
)
def check_catalog_key_parity(ctx: Context) -> CheckResult:
    """Vergleicht Apple-Stringskataloge mit gleichem Dateinamen sowie flache
    Godot-CSV-Tabellen (keys/de/en) und flache TS/JS-Literalkataloge
    mit Locale-Konstanten (z. B. `const de`, `const en`)
    in Katalogpfaden. Jede Sprache muss die Vereinigung der Schlüssel tragen.
    Template-Werte mit einfachen Member-Referenzen sind lesbar; es werden
    nur Schlüssel verglichen, keine Markenwerte oder Übersetzungen ausgeführt.

    Eine Katalogdatei, die nur in EINER Sprache existiert (z. B.
    InfoPlist.strings), hat nichts zum Vergleichen und zählt nicht als
    geprüft — null verglichene Kataloge sind nicht gemessen, nicht bestanden.
    JSON je Sprache (i18n/de.json, locales/en/common.json) auch verschachtelt.
    Verschachtelte oder dynamische TS/JS-Kataloge sind nicht unterstützt;
    erkannte dynamische Locale-Objekte verhindern ein vollständiges PASS.
    """
    title = "Sprachkataloge sind unvollständig oder Textschlüssel fehlen"
    groups: dict[str, dict[str, dict[str, int]]] = {}
    files = {}
    unsupported = []
    expected_keys = {}
    for sf in ctx.all_files():
        if sf.ext == ".json":
            if parsed := _json_locale_keys(sf):
                group, _, keys = parsed
                if keys is None:
                    unsupported.append(sf.rel)
                else:
                    groups.setdefault(group, {})[sf.rel] = keys
                    files[sf.rel] = sf.rel
            continue
        if sf.ext == ".csv":
            parsed = _godot_csv_locales(sf)
            if parsed is not None:
                locales, declared, invalid = parsed
                if invalid:
                    unsupported.append(sf.rel)
                    continue
                expected_keys[sf.rel] = set(declared)
                for locale, keys in locales.items():
                    identity = f"{sf.rel}::{locale}"
                    groups.setdefault(sf.rel, {})[identity] = keys
                    files[identity] = sf.rel
            continue
        if sf.ext in (".ts", ".js") and _CATALOG_PATH.search(sf.rel):
            locales, dynamic = _literal_locale_keys(sf)
            if dynamic:
                unsupported.append(sf.rel)
                continue
            for locale, keys in locales.items():
                identity = f"{sf.rel}::{locale}"
                groups.setdefault(sf.rel, {})[identity] = keys
                files[identity] = sf.rel
            continue
        if not _is_apple_catalog(sf):
            continue
        m = re.search(r"^(.*/)?[^/]+\.lproj/(.+)$", sf.rel)
        if not m:
            continue
        # Der Ordner über *.lproj gehört zur Identität: zwei Apps im Repo teilen keinen Katalog.
        name = (m.group(1) or "") + m.group(2)
        groups.setdefault(name, {})[sf.rel] = dict(reversed(_apple_keys(sf)))
        files[sf.rel] = sf.rel
    compared = {name: langs for name, langs in groups.items() if len(langs) >= 2}
    reference_findings, reference_units = csv_translation_references(ctx, _godot_csv_locales)
    if not compared and not reference_units:
        return unmeasured(
            "i18n.catalog_key_parity", title,
            "Keine unterstützten Kataloge in mindestens zwei Sprachen gefunden. "
            "Gemessen werden Apple .lproj/*.strings, Godot-CSV, JSON je Sprache und flache TS/JS-Locale-Konstanten. "
            "Dynamische Kataloge sind nicht gemessen."
            + "".join(f" Nur eine Sprache vorhanden: {next(iter(langs))}." for _, langs in sorted(groups.items())
                      if next(iter(langs)).endswith(".json")))
    findings: list[Finding] = reference_findings
    units = reference_units
    for name, langs in sorted(compared.items()):
        union = set().union(*(set(k) for k in langs.values()))
        union.update(expected_keys.get(name, set()))
        for rel, keys in sorted(langs.items()):
            units += 1
            for key in sorted(union - set(keys)):
                findings.append(Finding(
                    check_id="i18n.catalog_key_parity",
                    severity=Severity.WARNING,
                    message=f"Schlüssel '{key}' fehlt in {rel} (andere Sprachen "
                            f"von {name} haben ihn).",
                    file=files[rel],
                    fix="Fehlenden Übersetzungsschlüssel im Sprachkatalog ergänzen.",
                    guideline="CLAUDE.md § Grundsatz C",
                ))
    if unsupported and not findings:
        return unmeasured("i18n.catalog_key_parity", title,
                          "Dynamische oder nicht unterstützte Locale-Objekte: "
                          + ", ".join(sorted(unsupported)))
    return result_for("i18n.catalog_key_parity", title, findings, units,
                      "Sprachkataloge und literale Referenzen eingebundener Godot-CSV-Kataloge; dynamische Referenzen benötigen Laufzeitnachweise")
