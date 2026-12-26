"""Apple: SwiftUI navigation, typography and container traps.

Split from the original checks/apple.py; background and
shared helpers in _common.py.
"""

from __future__ import annotations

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

from ._common import PLATFORM


@register(
    "apple.swiftui_invisible_focus_target",
    "Unsichtbares fokussierbares SwiftUI-Ziel",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="Apple: Focus (SwiftUI)",
    self_tests=[
        SelfTestCase(
            name="gesund: sichtbarer Fokus-Button",
            files={"App/View.swift": "import SwiftUI\nstruct Screen: View { var body: some View { Button(\"Filter\") {}.focusable() } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: transparente Geometrie ohne Fokus",
            files={"App/View.swift": "import SwiftUI\nstruct Screen: View { var body: some View { Color.clear.frame(height: 1).background(GeometryReader { _ in Color.clear }) } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: auskommentierter Fokus-Prototyp",
            files={"App/View.swift": "import SwiftUI\n// Color.clear.frame(width: 1).focusable()\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: deaktiviertes Fokusziel",
            files={"App/View.swift": "import SwiftUI\nColor.clear.frame(width: 1).focusable( false )\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="defekt: ein Pixel breiter Fokus-Proxy",
            files={"App/View.swift": "import SwiftUI\nColor.clear\n    .frame(width: 1)\n    .focusable(!panelOpen)\n"},
            expect=Status.FAIL,
            expect_finding_contains="1 Pixel",
        ),
        SelfTestCase(
            name="defekt: ein Pixel hoher Fokus-Proxy",
            files={"App/View.swift": "import SwiftUI\nColor.clear.frame(height: 1).focusable()\n"},
            expect=Status.FAIL,
        ),
    ],
)
def check_swiftui_invisible_focus_target(ctx: Context) -> CheckResult:
    """Nur den eindeutig unsichtbaren, direkt verketteten 1-Pixel-Fall melden.

    Andere Fokus-Proxies können absichtlich und zugänglich sein; aus einem
    allgemeinen .focusable() folgt kein Fehler. Der Check bleibt advisory.
    """
    check_id = "apple.swiftui_invisible_focus_target"
    title = "Unsichtbares fokussierbares SwiftUI-Ziel"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured(check_id, title, "Keine Swift-Dateien gefunden.", PLATFORM)
    pattern = re.compile(
        r"\bColor\s*\.\s*clear\s*"
        r"\.frame\s*\(\s*(?:width|height)\s*:\s*1(?:\.0)?\s*\)\s*"
        r"\.focusable\s*\((?!\s*false\b)", re.MULTILINE
    )
    findings: list[Finding] = []
    for sf in swift:
        if "focusable" not in sf.text or "Color.clear" not in sf.text:
            continue
        body = strip_comments(sf.text, sf.ext)
        for match in pattern.finditer(body):
            line_no = body.count("\n", 0, match.start()) + 1
            findings.append(Finding(
                check_id=check_id,
                severity=Severity.WARNING,
                message="Color.clear mit 1 Pixel Größe ist fokussierbar, aber für Nutzende nicht sichtbar.",
                file=sf.rel,
                line=line_no,
                evidence=snippet(sf.lines[line_no - 1]),
                fix="Einen sichtbaren, beschrifteten Fokus-Button für diese Aktion anbieten und die Remote-Navigation auf tvOS prüfen.",
            ))
    return result_for(check_id, title, findings, len(swift), "Swift-Dateien", PLATFORM)


@register(
    "apple.swiftui_async_data_focus_write",
    "SwiftUI-Datenladung schreibt nach await direkt in FocusState",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="Apple: FocusState (SwiftUI)",
    references=["https://developer.apple.com/documentation/swiftui/focusstate/"],
    rationale=(
        "Ein FocusState-Wert wird bei Fokusverlust von SwiftUI geleert. Schreibt eine "
        "asynchrone load/fetch/refresh-Methode nach await direkt zurück, kann ein "
        "später Datenabschluss den Fokus einer inzwischen verdeckten Ansicht entfernen "
        "oder übernehmen. Der Check erkennt nur direkte Zuweisungen in solchen Methoden; "
        "Datenfluss über Helper, Bindings und Laufzeitreihenfolge bleiben ungemessen. "
        "Advisory, weil ein explizit koordinierter Fokuswechsel legitim sein kann."
    ),
    self_tests=[
        SelfTestCase(
            name="gesund: Laden aktualisiert nur Daten",
            files={"App/Library.swift": "@FocusState private var focusedId: String?\n@State private var items: [String] = []\nprivate func loadContent() async { let fresh = await fetchItems(); items = fresh }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: explizite synchrone Rückkehr setzt Fokus",
            files={"App/Library.swift": "@FocusState private var focusedId: String?\nprivate func restoreAfterReturn() { focusedId = \"42\" }\nprivate func loadContent() async { let fresh = await fetch(); items = fresh }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: gleichnamiger State ist kein FocusState",
            files={"App/Library.swift": "@State private var focusedId: String?\n@FocusState private var filterFocused: Bool\nprivate func loadContent() async { let value = await fetch(); focusedId = value }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: Textbeispiel ist keine Zuweisung",
            files={"App/Library.swift": "@FocusState private var focusedId: String?\nprivate func loadContent() async { await fetch(); print(\"focusedId = nil\") }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: gleichnamiger State in separatem Typ",
            files={"App/Library.swift": "struct Menu { @FocusState private var focusedId: String? }\nstruct Grid { @State private var focusedId: String?; private func loadContent() async { let value = await fetch(); focusedId = value } }\n"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="defekt: explizite self-Zuweisung im Typ",
            files={"App/Library.swift": "struct Grid { @FocusState private var focusedId: String?; private func loadContent() async { await fetch(); self.focusedId = nil } }\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="defekt: Reload löscht Fokus nach await",
            files={"App/Library.swift": "@FocusState private var focusedId: String?\nprivate func reloadGrid() async { let items = await fetch(); focusedId = nil }\n"},
            expect=Status.FAIL,
            expect_finding_contains="FocusState",
        ),
        SelfTestCase(
            name="defekt: bedingter Restore im Ladeabschluss",
            files={"App/Library.swift": "@FocusState private var focusedId: String?\nprivate func loadContent() async { let items = await fetch(); focusedId = restore ? items.first : nil }\n"},
            expect=Status.FAIL,
        ),
    ],
)
def check_swiftui_async_data_focus_write(ctx: Context) -> CheckResult:
    """Meldet eng begrenzte Daten-Methoden, die nach await FocusState schreiben."""
    check_id = "apple.swiftui_async_data_focus_write"
    title = "SwiftUI-Datenladung schreibt nach await direkt in FocusState"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured(check_id, title, "Keine Swift-Dateien gefunden.", PLATFORM)

    declaration = re.compile(r"@FocusState(?:\s*\([^)]*\))?\s+(?:(?:private|fileprivate|internal|public)\s+)*var\s+(\w+)")
    method = re.compile(r"\bfunc\s+((?:load|reload|refresh|fetch)\w*)\s*\([^)]*\)\s*async(?:\s+throws)?\s*(?:->\s*[^{}]+)?\{", re.I)
    string_literal = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\])*"')
    findings: list[Finding] = []
    measured = 0

    for sf in swift:
        if "@FocusState" not in sf.text or "await" not in sf.text:
            continue
        code = strip_comments(sf.text, sf.ext)
        code = string_literal.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), code)
        brace_ends: dict[int, int] = {}
        stack: list[int] = []
        for offset, char in enumerate(code):
            if char == "{":
                stack.append(offset)
            elif char == "}" and stack:
                brace_ends[stack.pop()] = offset
        types = [
            (match.end() - 1, brace_ends[match.end() - 1])
            for match in re.finditer(r"\b(?:struct|class(?!\s+func)|actor|extension)\s+\w+[^{}]*\{", code)
            if match.end() - 1 in brace_ends
        ]

        def owner(position: int) -> tuple[int, int] | None:
            enclosing = [scope for scope in types if scope[0] < position < scope[1]]
            return min(enclosing, key=lambda scope: scope[1] - scope[0]) if enclosing else None

        declared = [(match.group(1), owner(match.start())) for match in declaration.finditer(code)]
        for function in method.finditer(code):
            names = {name for name, scope in declared if scope == owner(function.start())}
            if not names:
                continue
            depth = 1
            end = function.end()
            while end < len(code) and depth:
                if code[end] == "{":
                    depth += 1
                elif code[end] == "}":
                    depth -= 1
                end += 1
            if depth:
                continue
            body_start = function.end()
            body = code[body_start:end - 1]
            awaited = re.search(r"\bawait\b", body)
            if awaited is None:
                continue
            measured += 1
            for name in names:
                assignment = re.search(rf"(?<![.\w])(?:self\s*\.\s*)?{re.escape(name)}\s*=(?!=)", body[awaited.end():])
                if assignment is None:
                    continue
                offset = body_start + awaited.end() + assignment.start()
                line_no = code.count("\n", 0, offset) + 1
                findings.append(Finding(
                    check_id=check_id,
                    severity=Severity.WARNING,
                    message=f"{function.group(1)} schreibt nach await direkt in FocusState '{name}'.",
                    file=sf.rel,
                    line=line_no,
                    evidence=snippet(sf.lines[line_no - 1]),
                    fix="Datenabschluss nur Daten aktualisieren lassen; Fokusziel als separaten, gültigen Rückkehrauftrag der sichtbaren View behandeln.",
                ))

    if measured == 0:
        return unmeasured(check_id, title, "Keine asynchrone SwiftUI-Datenladung mit FocusState gefunden.", PLATFORM)
    return result_for(check_id, title, findings, measured, "asynchrone Datenmethoden", PLATFORM)


# ===========================================================================
# SwiftUI Multiplattform
# ===========================================================================

def _files_reached_from_a_stack(swift: list) -> set[str]:
    """Dateien mit NavigationStack/-SplitView und alle, deren Ansichten von dort aus erzeugt werden.

    Der Stack steht meist in der App- oder Tab-Datei und die Ansicht daneben; an der eigenen Datei
    gemessen war jeder Befund der Stichprobe vom 26.12.2026 falsch.
    """
    bodies = {sf.rel: strip_comments(sf.text, sf.ext) for sf in swift}
    declared: dict[str, set[str]] = {}
    for rel, body in bodies.items():
        for name in re.findall(r"\bstruct\s+(\w+)\s*(?:<[^{]*>)?\s*:[^{]*\bView\b", body):
            declared.setdefault(name, set()).add(rel)
    reached = {rel for rel, body in bodies.items()
               if "NavigationStack" in body or "NavigationSplitView" in body}
    todo = list(reached)
    while todo:
        for name in set(re.findall(r"\b([A-Z]\w*)\s*[({]", bodies[todo.pop()])):
            for rel in declared.get(name, set()) - reached:
                reached.add(rel)
                todo.append(rel)
    return reached


@register(
    "apple.navigationdestination_not_at_root",
    ".navigationDestination steht nicht am NavigationStack-Root",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="swiftui_multiplatform_guideline.md § 3",
    self_tests=[
        SelfTestCase(
            name="Ziel ohne Stack",
            files={"App/Sub.swift": "import SwiftUI\nstruct Sub: View { var body: some View { List {}.navigationDestination(for: Int.self) { _ in Text(\"d\") } } }\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Ziel am Stack-Root",
            files={"App/Root.swift": "import SwiftUI\nstruct Root: View { var body: some View { NavigationStack { List {}.navigationDestination(for: Int.self) { _ in Text(\"d\") } } } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Stack in der App-Datei, Ziel in der erzeugten Ansicht",
            files={"App.swift": "import SwiftUI\nstruct RootView: View { var body: some View { NavigationStack { AgentList() } } }\n",
                   "AgentList.swift": "import SwiftUI\nstruct AgentList: View { var body: some View { List { Text(\"a\") }\n"
                                      "  .navigationDestination(for: String.self) { Text($0) } } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Stack im Projekt, der diese Ansicht nie erzeugt",
            files={"App.swift": "import SwiftUI\nstruct RootView: View { var body: some View { NavigationStack { Text(\"a\") } } }\n",
                   "AgentList.swift": "import SwiftUI\nstruct AgentList: View { var body: some View { List { Text(\"a\") }\n"
                                      "  .navigationDestination(for: String.self) { Text($0) } } }\n"},
            expect=Status.FAIL,
        ),
    ],
)
def check_navdest(ctx: Context) -> CheckResult:
    """Laut Guideline CRITICAL: ein .navigationDestination in einer Unteransicht
    wird auf macOS nicht gefunden und der Push passiert nicht."""
    title = ".navigationDestination steht nicht am NavigationStack-Root"
    swift = ctx.files(".swift")
    in_stack = _files_reached_from_a_stack(swift)
    if not swift:
        return unmeasured("apple.navigationdestination_not_at_root", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)
    findings: list[Finding] = []
    measured = 0
    for sf in swift:
        body = strip_comments(sf.text, sf.ext)
        if ".navigationDestination" not in body:
            continue
        measured += 1
        has_stack = sf.rel in in_stack
        for m in re.finditer(r"\.navigationDestination", body):
            line_no = body.count("\n", 0, m.start()) + 1
            if has_stack:
                continue
            raw = sf.lines[line_no - 1] if line_no <= len(sf.lines) else ""
            findings.append(Finding(
                check_id="apple.navigationdestination_not_at_root",
                severity=Severity.ERROR,
                message=".navigationDestination, aber kein NavigationStack führt zu dieser Ansicht.",
                file=sf.rel, line=line_no, evidence=snippet(raw),
                fix="An den NavigationStack-Root verschieben — in einer "
                    "Unteransicht findet macOS das Ziel nicht.",
                guideline="swiftui_multiplatform_guideline.md § 3",
            ))
    if measured == 0:
        return unmeasured("apple.navigationdestination_not_at_root", title,
                          "Kein .navigationDestination im Projekt.", PLATFORM)
    return result_for("apple.navigationdestination_not_at_root", title, findings,
                      measured, "Swift-Dateien mit navigationDestination", PLATFORM)


_OWN_SYSTEM_FONT = re.compile(r"\bfunc\s+system\s*\([^)]*\brelativeTo\b")


@register(
    "apple.system_font_relative_to",
    "Font.system mit nicht existentem relativeTo",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="swiftui_multiplatform_guideline.md",
    # Hart, auch ohne Profil: das ist kein Stilurteil, sondern ein
    # Compilerfehler — der Code uebersetzt nachweislich nicht. Ein
    # falsch-positiver Fall ist ausgeschlossen, weil die API nicht existiert
    # und eine eigene Überladung im Projekt den Check auf UNMEASURED stellt.
    safe_by_default=True,
    self_tests=[
        SelfTestCase(
            name="system mit relativeTo bricht den Build",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Image(systemName: \"x\").font(.system(size: 48, relativeTo: .largeTitle)) } }\n"},
            expect=Status.FAIL,
            expect_finding_contains="relativeTo",
        ),
        SelfTestCase(
            name="eigene Überladung im Projekt: der Aufruf übersetzt",
            files={"App/F.swift": "import SwiftUI\nextension Font {\n  static func system(size: CGFloat, relativeTo style: Font.TextStyle) -> Font { .custom(\"Inter\", size: size, relativeTo: style) }\n}\n",
                   "App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(.system(size: 20, relativeTo: .body)) } }\n"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="system ueber mehrere Zeilen",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(\n  .system(\n    size: 20,\n    relativeTo: .body\n  )\n) } }\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="custom mit relativeTo ist gueltig",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(.custom(\"Inter\", size: 20, relativeTo: .body)) } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="system ohne relativeTo ist gueltig",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(.system(size: 20, weight: .bold)) } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="beide Formen in einer Datei",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View {\n  Text(\"a\").font(.custom(\"Inter\", size: 12, relativeTo: .body))\n  Text(\"b\").font(.system(size: 12, relativeTo: .body))\n} }\n"},
            expect=Status.FAIL,
        ),
    ],
)
def check_system_font_relative_to(ctx: Context) -> CheckResult:
    """'Font.system(size:relativeTo:)' gibt es nicht — der Compiler meldet
    "Extra argument 'relativeTo' in call".

    'relativeTo:' traegt nur 'Font.custom(_:size:relativeTo:)'. Fuer System-
    Schriften ist die Skalierung ein offener Feature-Request (FB9772279), kein
    vorhandener Parameter.

    Warum das ein eigener Check ist und nicht der Dynamic-Type-Check: der
    Compiler bricht bei der ERSTEN fehlerhaften Stelle je Datei ab, meldet also
    nie die uebrigen. Und weil der falsche Aufruf den Basistyp des Arguments
    unbestimmt laesst, kommt als Folgefehler ein irrefuehrendes "Cannot infer
    contextual base in reference to member 'largeTitle'" dazu — zwei Meldungen
    fuer eine Ursache. Gemessen wird deshalb die Eigenschaft ueber alle
    Fundstellen hinweg, nicht die eine, die Xcode gerade zeigt.
    """
    title = "Font.system mit nicht existentem relativeTo"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.system_font_relative_to", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)

    findings: list[Finding] = []
    sources = [(sf, strip_comments(sf.text, sf.ext)) for sf in swift]
    if any(_OWN_SYSTEM_FONT.search(text) for _, text in sources):
        return unmeasured("apple.system_font_relative_to", title,
                          "Projekt definiert ein eigenes system(…relativeTo:).", PLATFORM)
    for sf, text in sources:
        # Auf die Verwendung ankern, nicht auf den Namen: gesucht ist der
        # Aufruf '.system(' und dann sein EIGENER Argumentbereich bis zur
        # passenden schliessenden Klammer. Ein Suchfenster fester Zeichenzahl
        # waere eine Vermutung ueber Formatierung — '.custom(...)' in der
        # Zeile davor oder danach wuerde sonst mitgelesen.
        for m in re.finditer(r"\.system\s*\(", text):
            depth, i, end = 0, m.end() - 1, None
            while i < len(text):
                c = text[i]
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        end = i
                        break
                i += 1
            if end is None:
                continue  # unbalanciert — keine Aussage moeglich
            args = text[m.end():end]
            # Verschachtelte Aufrufe ausblenden, damit ein '.custom(..,
            # relativeTo:)' INNERHALB der system-Argumente nicht faelschlich
            # als dessen eigenes Argument zaehlt.
            flat, d = [], 0
            for c in args:
                if c == "(":
                    d += 1
                elif c == ")":
                    d -= 1
                elif d == 0:
                    flat.append(c)
            if "relativeTo:" not in "".join(flat):
                continue
            line_no = text.count("\n", 0, m.start()) + 1
            raw = sf.lines[line_no - 1] if 0 < line_no <= len(sf.lines) else ""
            findings.append(Finding(
                check_id="apple.system_font_relative_to", severity=Severity.ERROR,
                message="Font.system(size:relativeTo:) existiert nicht — "
                        "Compiler: \"Extra argument 'relativeTo' in call\".",
                file=sf.rel, line=line_no, evidence=snippet(raw.strip()),
                fix="relativeTo entfernen und einen Text-Style nehmen "
                    "(.largeTitle, .title2), oder für eine eigene Schrift auf "
                    "'.custom(_:size:relativeTo:)' wechseln. Für skalierende "
                    "SF-Symbols: '.font(.largeTitle)' plus '.imageScale(.large)'.",
            ))
    return result_for("apple.system_font_relative_to", title, findings,
                      len(swift), "Swift-Dateien", PLATFORM)


# Ab dieser Größe ist ein SF Symbol ein Schmuckbild (leere Liste, Startbild) und kein Text. Gemessen
# am 26.12.2026: Die großen Symbole der Stichprobe hatten 56, 60 und 70 pt, das bedienbare 13 pt.
DECORATIVE_SYMBOL_PT = 40


def _on_symbol_image(lines: list[str], line_no: int) -> bool:
    """Hängt der Modifier dieser Zeile an `Image(systemName:)`? Geht die Modifier-Kette zurück."""
    index = line_no - 1
    while index > 0 and lines[index].strip().startswith("."):
        index -= 1
    return "Image(systemName:" in lines[index]


@register(
    "apple.hardcoded_font_size",
    "Feste Schriftgröße statt Text-Style",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="swiftui_multiplatform_guideline.md / IOS_DEBUGGING_GUIDELINES.md",
    self_tests=[
        SelfTestCase(
            name="feste Punktgroesse",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(.system(size: 13)) } }\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Text-Style statt Punktgroesse",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(.body) } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="custom mit relativeTo skaliert mit",
            files={"App/V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(\"x\").font(.custom(\"Inter\", size: 13, relativeTo: .body)) } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="großes Schmucksymbol ist kein Text",
            files={"V.swift": 'Image(systemName: "skis")\n    .symbolRenderingMode(.hierarchical)\n    .font(.system(size: 60))\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="kleines Symbol und großer Text bleiben Befunde",
            files={"V.swift": 'Image(systemName: "plus")\n    .font(.system(size: 13))\nText(title)\n    .font(.system(size: 60))\n'},
            expect=Status.FAIL,
            expect_findings=2,
        ),
    ],
)
def check_font_sizes(ctx: Context) -> CheckResult:
    """Eine feste Punktgröße ignoriert Dynamic Type — die Anzeige skaliert für
    sehbehinderte Nutzer nicht mit."""
    title = "Feste Schriftgröße statt Text-Style"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.hardcoded_font_size", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)
    pat = re.compile(r"\.font\(\s*\.system\(\s*size:\s*(\d+)")
    findings: list[Finding] = []
    for sf in swift:
        for line_no, m, raw in iter_matches(sf, pat):
            if "relativeTo:" in raw and ".custom(" in raw:
                continue  # .custom(_:size:relativeTo:) skaliert mit, ist richtig
            if int(m.group(1)) >= DECORATIVE_SYMBOL_PT and _on_symbol_image(sf.lines, line_no):
                continue
            findings.append(Finding(
                check_id="apple.hardcoded_font_size", severity=Severity.WARNING,
                message=f"Feste Schriftgröße {m.group(1)}pt ohne relativeTo.",
                file=sf.rel, line=line_no, evidence=snippet(raw),
                fix="Text-Style verwenden (.body, .headline), oder für eine "
                    "eigene Schrift '.custom(_:size:relativeTo:)'. Es gibt "
                    "KEIN '.system(size:relativeTo:)' — siehe "
                    "apple.system_font_relative_to.",
            ))
    return result_for("apple.hardcoded_font_size", title, findings, len(swift),
                      "Swift-Dateien", PLATFORM)


# ===========================================================================
# macOS: NavigationSplitView Detail-Bereich ohne .navigationTitle
# ===========================================================================

# In macOS SwiftUI reserviert eine NavigationSplitView für die Detail-Pane
# automatisch einen leeren grauen Toolbar-/Header-Platzhalter, wenn an der
# Detailansicht kein .navigationTitle(...) gebunden ist. Dieser leere Balken
# überlagert den oberen Inhalt (Forms, ScrollViews, Eingabefelder).
# Belegt: reale macOS-App, 19.09.2026 — Ein grauer Balken verdeckte Textfelder im Formular,
# bis .navigationTitle(...) an der Detailansicht gesetzt wurde.

def _sets_title(block: str, body: str, titled: set[str]) -> bool:
    """Setzt der Detail-Bereich einen Titel: direkt, über eine eigene Ansicht oder über eine
    Property/Funktion derselben Datei?"""
    if ".navigationTitle(" in block:
        return True
    names = set(re.findall(r"\b[A-Za-z_]\w*\b", block))
    if names & titled:
        return True
    for m in re.finditer(r"\b(?:var|func)\s+(\w+)\b[^{=]*\bsome\s+View\s*\{", body):
        if m.group(1) not in names or m.group(1) == "body":
            continue
        inner = body[m.end():].split("\n    }\n")[0]
        if ".navigationTitle(" in inner or set(re.findall(r"\b[A-Z]\w*\b", inner)) & titled:
            return True
    return False


@register(
    "apple.splitview_detail_without_navigation_title",
    "NavigationSplitView Detail-Ansicht ohne .navigationTitle erzeugt grauen Header-Überlagerungsstreifen",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="IOS_DEBUGGING_GUIDELINES.md § SwiftUI-Container-Fallen",
    self_tests=[
        SelfTestCase(
            name="Detail ohne navigationTitle",
            files={"Sources/App/SettingsView.swift":
                   "import SwiftUI\n"
                   "struct SettingsView: View {\n"
                   "  var body: some View {\n"
                   "    NavigationSplitView {\n"
                   "      Text(\"Sidebar\")\n"
                   "    } detail: {\n"
                   "      Form { Text(\"Inhalt\") }\n"
                   "    }\n"
                   "  }\n"
                   "}\n"},
            expect=Status.FAIL,
            expect_finding_contains="NavigationSplitView",
        ),
        SelfTestCase(
            name="Detail mit navigationTitle",
            files={"Sources/App/SettingsView.swift":
                   "import SwiftUI\n"
                   "struct SettingsView: View {\n"
                   "  var body: some View {\n"
                   "    NavigationSplitView {\n"
                   "      Text(\"Sidebar\")\n"
                   "    } detail: {\n"
                   "      Form { Text(\"Inhalt\") }\n"
                   "        .navigationTitle(\"Detail\")\n"
                   "    }\n"
                   "  }\n"
                   "}\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Titel steht in der eigenen Detail-Ansicht",
            files={"Sources/App/SettingsView.swift":
                   "import SwiftUI\n"
                   "struct SettingsView: View {\n"
                   "  var body: some View {\n"
                   "    NavigationSplitView {\n"
                   "      Text(\"Sidebar\")\n"
                   "    } detail: {\n"
                   "      ServerForm()\n"
                   "    }\n"
                   "  }\n"
                   "}\n",
                   "Sources/App/ServerForm.swift":
                   "import SwiftUI\nstruct ServerForm: View { var body: some View { Form { Text(\"Inhalt\") }.navigationTitle(\"Server\") } }\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_splitview_detail_title(ctx: Context) -> CheckResult:
    title = "NavigationSplitView Detail-Ansicht ohne .navigationTitle erzeugt grauen Header-Überlagerungsstreifen"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.splitview_detail_without_navigation_title", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)

    callers = 0
    findings: list[Finding] = []
    pat = re.compile(r"\bNavigationSplitView\b\s*\{")
    titled = {name for sf in swift if ".navigationTitle(" in sf.text
              for name in re.findall(r"\bstruct\s+(\w+)", strip_comments(sf.text, sf.ext))}
    for sf in swift:
        body = strip_comments(sf.text, sf.ext)
        if not pat.search(body):
            continue
        # Suche detail: { ... }
        for m in re.finditer(r"\bdetail\s*:\s*\{", body):
            callers += 1
            # Finde zugehörige schließende Klammer
            depth, i = 1, m.end()
            while i < len(body) and depth:
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                i += 1
            block = body[m.end(): i - 1]
            if not _sets_title(block + body[i: i + 400].split("\n    }\n")[0], body, titled):
                line_no = body.count("\n", 0, m.start()) + 1
                raw = sf.lines[line_no - 1] if line_no <= len(sf.lines) else ""
                findings.append(Finding(
                    check_id="apple.splitview_detail_without_navigation_title",
                    severity=Severity.WARNING,
                    message="NavigationSplitView Detail-Ansicht ohne .navigationTitle(...): "
                            "macOS reserviert einen leeren grauen Toolbar-Header, der "
                            "den oberen Inhalt (Text/Formulare) überlagert.",
                    file=sf.rel, line=line_no, evidence=snippet(raw),
                    fix="An der Detail-View '.navigationTitle(...)' setzen, damit macOS "
                        "die Toolbar-Integration sauber abschließt.",
                    guideline="IOS_DEBUGGING_GUIDELINES.md § SwiftUI-Container-Fallen",
                ))
    if not callers:
        return unmeasured("apple.splitview_detail_without_navigation_title", title,
                          "Keine NavigationSplitView mit detail:-Block gefunden.", PLATFORM)
    return result_for("apple.splitview_detail_without_navigation_title", title, findings,
                      callers, "NavigationSplitView-Detail-Blöcke", PLATFORM)


# ===========================================================================
# macOS: Kollidierende Breiten-Modifier in SplitView- / Inspector-Inhalten
# ===========================================================================

# In macOS SwiftUI führt das Setzen von idealWidth zusammen mit minWidth
# oder maxWidth: .infinity an ScrollViews oder Container-Views innerhalb
# von NavigationSplitView oder .inspector zu einem fatalen AppKit-Loop:
# NSHostingView versucht SizeConstraints per NSLayoutConstraint.setConstant
# während des updateConstraints-Passes anzupassen. Das triggert constraintsDidChangeInEngine,
# was einen erneuten Constraint-Pass verlangt. Bei schmalen Fenstern oder
# nachträglich erscheinenden Scrollbalken führt dies unweigerlich zum Crash:
# 'NSGenericException: The window has been marked as needing another Update Constraints in Window pass'.
# Richtlinie: Spaltenbreiten gehören ausschließlich an den Container (.inspectorColumnWidth),
# innere Views dürfen keine kollidierenden idealWidth-/minWidth-Frames setzen.

@register(
    "apple.splitview_inner_width_conflict",
    "Kollidierende Breiten-Modifier (idealWidth mit minWidth/maxWidth) an Inspector- oder Scroll-Inhalten",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § macOS SplitView / AutoLayout Constraint-Loops",
    self_tests=[
        SelfTestCase(
            name="ScrollView mit idealWidth und minWidth/maxWidth",
            files={"Sources/App/InspectorView.swift":
                   "import SwiftUI\n"
                   "struct InspectorView: View {\n"
                   "  var body: some View {\n"
                   "    ScrollView {\n"
                   "      Text(\"Details\")\n"
                   "    }\n"
                   "    .frame(minWidth: 260, idealWidth: 280, maxWidth: .infinity)\n"
                   "  }\n"
                   "}\n"},
            expect=Status.FAIL,
            expect_finding_contains="idealWidth",
        ),
        SelfTestCase(
            name="Inspector View ohne kollidierende Idealbreite",
            files={"Sources/App/InspectorView.swift":
                   "import SwiftUI\n"
                   "struct InspectorView: View {\n"
                   "  var body: some View {\n"
                   "    ScrollView {\n"
                   "      Text(\"Details\")\n"
                   "    }\n"
                   "    .frame(maxWidth: .infinity, maxHeight: .infinity)\n"
                   "  }\n"
                   "}\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Fester Frame ist erlaubt",
            files={"Sources/App/IconView.swift":
                   "import SwiftUI\n"
                   "struct IconView: View {\n"
                   "  var body: some View {\n"
                   "    Image(\"icon\")\n"
                   "      .frame(width: 44, height: 44)\n"
                   "  }\n"
                   "}\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_splitview_inner_width_conflict(ctx: Context) -> CheckResult:
    title = "Kollidierende Breiten-Modifier (idealWidth mit minWidth/maxWidth) an Inspector- oder Scroll-Inhalten"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.splitview_inner_width_conflict", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)

    findings: list[Finding] = []
    # Match .frame(...) containing idealWidth: and (minWidth: or maxWidth:)
    pat = re.compile(r"\.frame\s*\(([^)]*)\)", re.DOTALL)
    for sf in swift:
        body = strip_comments(sf.text, sf.ext)
        if ".frame" not in body or "idealWidth" not in body:
            continue
        for m in pat.finditer(body):
            args = m.group(1)
            if "idealWidth" in args and ("minWidth" in args or "maxWidth" in args):
                start_pos = max(0, m.start() - 300)
                context_prefix = body[start_pos:m.start()]
                is_scroll = "ScrollView" in context_prefix
                is_inspector_or_split = any(k in sf.rel or k in body for k in ("Inspector", "SplitView", "inspector", "Sidebar"))
                if is_scroll or is_inspector_or_split:
                    line_no = body.count("\n", 0, m.start()) + 1
                    raw = sf.lines[line_no - 1] if line_no <= len(sf.lines) else ""
                    findings.append(Finding(
                        check_id="apple.splitview_inner_width_conflict",
                        severity=Severity.ERROR,
                        message="Kollidierender Breiten-Modifier (.frame mit idealWidth und min/maxWidth): "
                                "Führt in macOS SplitView- und Inspector-Hosting zu endlosen "
                                "AppKit-Constraint-Passes (Absturz 'Update Constraints in Window pass').",
                        file=sf.rel, line=line_no, evidence=snippet(raw),
                        fix="idealWidth/minWidth an inneren Views entfernen und die Spaltenbreite "
                            "nur am Container (.inspectorColumnWidth) steuern. "
                            "Innere ScrollViews mit .frame(maxWidth: .infinity, maxHeight: .infinity) fließen lassen.",
                        guideline="IOS_DEBUGGING_GUIDELINES.md § macOS SplitView / AutoLayout Constraint-Loops",
                    ))
    return result_for("apple.splitview_inner_width_conflict", title, findings,
                      len(swift), "Swift-Dateien", PLATFORM)


# ====================================================
# String(localized:) in SwiftUI View
# ====================================================


@register(
    "apple.string_localized_in_swiftui",
    "String(localized:) in SwiftUI-View umgeht SwiftUI-Locale-Environment",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="CLAUDE.md § Lokalisierung",
    self_tests=[
        SelfTestCase(
            name="String(localized:) in SwiftUI View",
            files={"Sources/App/SettingsView.swift":
                   "import SwiftUI\n"
                   "struct SettingsView: View {\n"
                   "  var body: some View {\n"
                   "    Button(String(localized: \"Abmelden\")) { }\n"
                   "  }\n"
                   "}\n",
                   "App.swift": "import SwiftUI\nstruct R: View { var body: some View { SettingsView().environment(\\.locale, Locale(identifier: \"de\")) } }\n"},
            expect=Status.FAIL,
            expect_finding_contains="String(localized",
        ),
        SelfTestCase(
            name="Native SwiftUI LocalizedStringKey",
            files={"Sources/App/SettingsView.swift":
                   "import SwiftUI\n"
                   "struct SettingsView: View {\n"
                   "  var body: some View {\n"
                   "    Button(\"Abmelden\") { }\n"
                   "  }\n"
                   "}\n",
                   "App.swift": "import SwiftUI\nstruct R: View { var body: some View { SettingsView().environment(\\.locale, Locale(identifier: \"de\")) } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="nicht gemessen: keine eigene Sprachwahl im Projekt",
            files={"V.swift": "import SwiftUI\nstruct V: View { var body: some View { Text(String(localized: \"Abmelden\")) } }\n"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="Keine Swift-Dateien",
            files={},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_string_localized_in_swiftui(ctx: Context) -> CheckResult:
    title = "String(localized:) in SwiftUI-View umgeht SwiftUI-Locale-Environment"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.string_localized_in_swiftui", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)

    # Ohne gesetztes `\.locale` gibt es nichts zu umgehen: beide Wege lesen dann die
    # Systemsprache (zwei von drei Projekten der Stichprobe vom 26.12.2026).
    if not any(re.search(r"\.environment\(\s*\\\.locale\b", strip_comments(sf.text, sf.ext)) for sf in swift):
        return unmeasured("apple.string_localized_in_swiftui", title,
                          "Das Projekt setzt .environment(\\.locale, …) nirgends — keine eigene Sprachwahl.",
                          PLATFORM)

    findings: list[Finding] = []
    pat = re.compile(r"String\s*\(\s*localized\s*:\s*(\"[^\"]*\")\s*\)")
    for sf in swift:
        body = strip_comments(sf.text, sf.ext)
        if "String(localized:" not in body and "String(localized :" not in body:
            continue
        if "View" not in body or ("body:" not in body and "some View" not in body):
            continue
        for m in pat.finditer(body):
            line_no = body.count("\n", 0, m.start()) + 1
            raw = sf.lines[line_no - 1] if line_no <= len(sf.lines) else ""
            findings.append(Finding(
                check_id="apple.string_localized_in_swiftui",
                severity=Severity.ERROR,
                message=f"String(localized: {m.group(1)}) in SwiftUI-View umgeht das "
                        "SwiftUI-Locale-Environment (\\.locale). Bei In-App-Sprachwechseln oder "
                        "Sheets/Modals wird die gewählte Sprache ignoriert und stattdessen die "
                        "System-Locale von Foundation verwendet.",
                file=sf.rel, line=line_no, evidence=snippet(raw),
                fix=f"Native SwiftUI-Literale wie Text({m.group(1)}) oder Button({m.group(1)}) "
                    "verwenden, die automatisch LocalizedStringKey nutzen und \\.locale respektieren.",
                guideline="CLAUDE.md § Lokalisierung",
            ))
    return result_for("apple.string_localized_in_swiftui", title, findings,
                      len(swift), "Swift-Dateien", PLATFORM)
