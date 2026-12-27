"""Universal: brand names stay in their single source.

Split from the original checks/universal.py; background and
shared helpers in _common.py.
"""

from __future__ import annotations

import os
import re

from ruttla.core import (
    CheckResult,
    Context,
    Finding,
    register,
    result_for,
    SelfTestCase,
    Severity,
    snippet,
    Status,
    strip_comments,
    unmeasured,
)

from ._common import (
    _brand_candidates, brand_ascii_fragment, brand_pattern, MARKUP_EXTS, NON_PRODUCT_PATH, SOURCE_EXTS,
)


# Docstring: dreifach gequotet am Anweisungsanfang (Dateibeginn oder nach einem ':'-Zeilenende).
# Eine Zuweisung oder ein Argument mit dreifachen Quotes bleibt Anzeigetext.
_DOCSTRING = re.compile(
    r"""(?:\A\s*|:[ \t]*\n[ \t]*)[rRuU]?(?:\"\"\"(?:[^\"\\]|\\.|\"(?!\"\"))*\"\"\"|'''(?:[^'\\]|\\.|'(?!''))*''')""", re.S)


@register(
    "brand.hardcoded_in_display",
    "Markenname steht fest im Anzeigepfad",
    severity=Severity.ERROR,
    guideline="CLAUDE.md § Architektur-Grundsatz A",
    self_tests=[
        SelfTestCase(
            name="Markenname im JSX",
            files={
                "package.json": '{"name": "acme-web"}',
                "src/App.tsx": 'export const A = () => <h1>Willkommen bei Acme</h1>;\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="Acme",
        ),
        SelfTestCase(
            name="Plugin-Paket liefert keine Marke",
            files={
                "package.json": '{"name": "acme-web"}',
                "native/acme-apple-sign-in/package.json":
                    '{"name": "acme-apple-sign-in", "capacitor": {"ios": {"src": "ios"}}}',
                "src/App.tsx": 'export const A = () => <button>Mit Apple fortfahren</button>;\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Plugin-Paket verdeckt die echte Marke nicht",
            files={
                "package.json": '{"name": "acme-web"}',
                "native/acme-apple-sign-in/package.json":
                    '{"name": "acme-apple-sign-in", "capacitor": {"ios": {"src": "ios"}}}',
                "src/App.tsx": 'export const A = () => <h1>Willkommen bei Acme</h1>;\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="Acme",
        ),
        SelfTestCase(
            name="Unterpaket ohne Plugin-Manifest zaehlt weiter",
            files={
                "package.json": '{"name": "web"}',
                "apps/acme-shop/package.json": '{"name": "acme-shop"}',
                "src/App.tsx": 'export const A = () => <h1>Willkommen bei Acme</h1>;\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="Acme",
        ),
        SelfTestCase(
            name="Markenname nur in der Quelle",
            files={
                "package.json": '{"name": "acme-web"}',
                "src/brand.ts": 'export const BRAND = { name: "Acme" };\n',
                "src/App.tsx": 'import { BRAND } from "./brand";\nexport const A = () => <h1>{BRAND.name}</h1>;\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Swift-Package-Modulnamen sind technische Verträge",
            files={
                "App.xcodeproj/project.pbxproj": 'INFOPLIST_KEY_CFBundleDisplayName = Acme;\n',
                "tools/Package.swift": 'import PackageDescription\nlet package = Package(\n name: "Acme",\n products: [.library(name: "Acme", targets: ["Acme"])],\n targets: [.target(name: "Acme"), .testTarget(name: "Tests", dependencies: ["Acme"])]\n)\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Manifest-Ausnahme verschluckt keinen SwiftUI-Anzeigetext",
            files={
                "App.xcodeproj/project.pbxproj": 'INFOPLIST_KEY_CFBundleDisplayName = Acme;\n',
                "tools/Package.swift": 'import PackageDescription\nlet package = Package(name: "Acme")\nText("Willkommen bei Acme")\n',
            },
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="SwiftUI-Text traegt Anzeigenamen aus dem Xcode-Projekt",
            files={
                "App.xcodeproj/project.pbxproj":
                    'INFOPLIST_KEY_CFBundleDisplayName = Acme;\nPRODUCT_NAME = "$(TARGET_NAME)";\n',
                "App/AuthView.swift": 'struct A: View { var body: some View { Text("Willkommen bei Acme") } }\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="Acme",
        ),
        SelfTestCase(
            name="Swift-Entwicklerlog und Testimport sind kein Anzeigepfad",
            files={
                "App.xcodeproj/project.pbxproj": 'INFOPLIST_KEY_CFBundleDisplayName = Acme;\n',
                "App/Brand.swift": 'enum Brand { static let name = "Acme" }\n',
                "App/AuthView.swift": 'struct A: View { var body: some View { Text(Brand.name) } }\n'
                                      'func f() { print("[Acme] tap"); NSLog("Acme start") }\n',
                "Tests/ATests.swift": '@testable import Acme\n',
                "App/Api.swift": 'let clientIdentifier = "acme-tvos-client"\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(name="gesund: einzelne Wörter eines mehrteiligen Namens", files={
            "package.json": '{"name":"social-acme-race"}',
            "src/App.tsx": 'export const A = () => <h1>Social media, next race</h1>;\n',
        }, expect=Status.PASS),
        SelfTestCase(name="defekt: mehrteiliger Name in Anzeigeschreibweise", files={
            "package.json": '{"name":"social-acme-race"}',
            "src/App.tsx": 'export const A = () => <h1>Willkommen bei Social Acme Race</h1>;\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="defekt: Kurzform und kaufmännisches Und", files={
            "project.godot": 'config/name="Acme-and-Race Online Edition"\n',
            "menu.gd": 'title.text = "ACME & RACE"\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="gesund: Unterpaket neben benanntem Wurzelpaket, Import, Docstring", files={
            "package.json": '{"name":"acme"}',
            "packages/gmail/package.json": '{"name":"@acme/gmail"}',
            "src/App.tsx": "import { x } from '@acme/gmail';\nexport const A = () => <p>Mit Gmail verbinden</p>;\n",
            "gen.py": '"""Generator für Acme Figuren."""\ndef f():\n    """Baut Acme um."""\n',
        }, expect=Status.PASS),
        SelfTestCase(name="defekt: mehrzeiliger Text in Python ist kein Docstring", files={
            "package.json": '{"name":"acme"}',
            "gen.py": 'TEXT = """\nWillkommen bei Acme heute\n"""\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="gesund: Dateipfad und Maschinenkennungen", files={
            "package.json": '{"name":"acme-web"}',
            "probe.swift": 'let url = root.appendingPathComponent("Acme-Probe")\n',
            "probe.py": 'name = "Acme-Test-" + family\nif parent != "Acme-Test": pass\n',
            "probe.js": 'run(callback, "acme_storage_key");\n',
        }, expect=Status.PASS),
        SelfTestCase(name="defekt: SwiftUI zeigt dieselbe Maschinenkennung", files={
            "package.json": '{"name":"acme-web"}',
            "probe.swift": 'Text("Acme-Probe")\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="defekt: JSX zeigt dieselbe Maschinenkennung", files={
            "package.json": '{"name":"acme-web"}',
            "probe.tsx": 'const a = <h1>Acme-Probe</h1>;\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="defekt: Pfad auf gleicher Zeile verdeckt keinen Text", files={
            "package.json": '{"name":"acme-web"}',
            "probe.swift": 'root.appendingPathComponent("Acme-Probe"); Text("Acme-Probe")\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="gesund: interpolierter Swift-Dateipfad", files={
            "package.json": '{"name":"acme-web"}',
            "probe.swift": 'root.appendingPathComponent("Acme-Test-\\(UUID().uuidString)")\n',
        }, expect=Status.PASS),
        SelfTestCase(name="defekt: interpolierter Swift-Anzeigetext", files={
            "package.json": '{"name":"acme-web"}',
            "probe.swift": 'Text("Acme-Test-\\(UUID().uuidString)")\n',
        }, expect=Status.FAIL),
        # Belegt 31.10.2026 (Mac-App eines Nutzerprojekts): 12 von 15 Befunden waren Testnamen und die
        # Ziel-/Kommentarzeilen eines pbxproj-Generators — Verträge, kein Anzeigetext.
        SelfTestCase(name="gesund: Testnamen und pbxproj-Generator", files={
            "package.json": '{"name":"acme-web"}',
            "Tests/AcmeTests/CoreTests.swift": '@Suite("Acme Core Tests")\nstruct T {}\n',
            "scripts/gen.py": 'lines.append(f"\\t\\t{TID} /* Acme */ = {{")\n'
                              'lines.append("\\t\\t\\tname = Acme;")\n'
                              'lines.append("\\t\\t\\tproductName = Acme;")\n'
                              'lines.append(f"{L} /* Build configuration list for PBXNativeTarget \\"Acme\\" */")\n',
        }, expect=Status.PASS),
        SelfTestCase(name="defekt: Anzeigename im pbxproj-Generator", files={
            "package.json": '{"name":"acme-web"}',
            "scripts/gen.py": "settings = {'INFOPLIST_KEY_CFBundleDisplayName': 'Acme'}\n",
        }, expect=Status.FAIL),
        SelfTestCase(name="defekt: Anzeigetext hinter einem Kommentar im Literal", files={
            "package.json": '{"name":"acme-web"}',
            "probe.swift": 'Text("/* x */ Acme")\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="defekt: Anzeigetext in App-Datei mit Test im Namen", files={
            "package.json": '{"name":"acme-web"}',
            "Sources/App/ContestView.swift": 'Text("Acme")\n',
        }, expect=Status.FAIL),
    ],
)
def check_brand_hardcoded(ctx: Context) -> CheckResult:
    """Misst die EIGENSCHAFT "kein fester Markentext im Anzeigepfad".

    Bewusst NICHT geprüft wird, ob ein bestimmter Import vorliegt — das wäre
    eine Bauform-Vorschrift und verböte die bessere Lösung.

    Die Brand-Quelldateien selbst sind ausgenommen: dort GEHÖRT der Name hin.
    Technische Bezeichner (Bundle-IDs, Tabellen, Storage-Keys) sind Verträge,
    keine Textänderung — sie werden nicht gemeldet.
    """
    title = "Markenname steht fest im Anzeigepfad"
    brands = list({name.casefold(): name for name in _brand_candidates(ctx)}.values())
    if not brands:
        return unmeasured(
            "brand.hardcoded_in_display", title,
            "Kein Markenname ermittelbar. In .ruttla.toml unter "
            "[brand] names = [\"...\"] eintragen, damit dieser Check misst.",
        )
    patterns = [(brand_ascii_fragment(ctx, brand), brand_pattern(ctx, brand)) for brand in brands]

    source_globs = ctx.config.brand_source_globs or [
        "*brand*", "*Brand*", "*config*", "*Config*", "*constants*",
        "*Constants*", "*strings*", "*Strings*", "*i18n*", "*locale*",
        "*theme*", "*Theme*", "*.json", "*.plist", "*.pbxproj", "*.md",
        "*.lock", "*.toml", "*.cfg", "*.godot", "*.csproj", "*.podspec",
    ]

    def is_brand_source(rel: str) -> bool:
        base = os.path.basename(rel)
        import fnmatch
        return any(fnmatch.fnmatch(base, g) or fnmatch.fnmatch(rel, g)
                   for g in source_globs)

    # Technische Verträge — Umbenennen dort ist eine Migration, kein Textfix.
    contract_ctx = re.compile(
        r"(bundleIdentifier|PRODUCT_BUNDLE_IDENTIFIER|localStorage|sessionStorage"
        r"|from\s*\(|\bfrom\s+[\"']|\.from\(|table\s*[:=]|bucket|schema"
        r"|package\s|namespace\s|^\s*(?:@testable\s+)?import\s|require\s*\(|#include"
        r"|url\s*[:=]|href\s*=|src\s*=|\bpath\b|\bclassName\b|data-testid"
        # Geräte-/Client-Kennungen sind registrierte Identitäten beim Dienst.
        r"|identifier|client[-_]?id"
        # Ziel-/Produktnamen im pbxproj-Format (von Generatoren geschrieben).
        # (`\\t` davor: im Generator-Literal steht das Escape, kein Tabulator.)
        r"|(?:(?<![A-Za-z0-9_])|(?<=\\t))(?:name|productName|PRODUCT_NAME|TARGET_NAME)"
        r"\s*=\s*\w+;"
        r")",
        re.IGNORECASE,
    )
    decl_before = re.compile(
        r"\b(?:interface|type|class|struct|enum|extends|implements|func|"
        r"function|def|const|let|var|protocol|actor|new|instanceof|as)\s+$"
        r"|[:<]\s*$|\.\s*$"
    )
    # Offener Aufruf einer Log-/Debugfunktion links vom Treffer.
    dev_output = re.compile(
        r"\b(?:print|dbgPrint|debugPrint|debugLog|NSLog|os_log|dump|fatalError"
        r"|assert(?:ionFailure)?|precondition(?:Failure)?|console\.\w+"
        r"|logger\.\w+|log\.\w+)\s*\([^()]*$"
    )
    machine_literal = re.compile(r'''["']([A-Za-z0-9]+(?:[_./:-][A-Za-z0-9]*)+)["']''')
    display_sink = re.compile(
        r"\b(?:Text|Label|Button|title|caption|header|subheader|markdown|write|"
        r"navigationTitle|navigationSubtitle|tooltip|help|setText)\s*\([^()]*$"
        r"|\b(?:text|textContent|innerText|label|title|placeholder|aria-label|alt)\s*[:=]\s*$", re.I)
    findings: list[Finding] = []
    units = 0
    from ...guard import is_test_file  # gleiche Test-Erkennung wie der Umgehungswächter

    for sf in ctx.files(*SOURCE_EXTS, *MARKUP_EXTS):
        # Testcode wird nie ausgeliefert: Suite- und Testnamen sieht kein Nutzer.
        if is_brand_source(sf.rel) or is_test_file(sf.rel) or NON_PRODUCT_PATH.search(sf.rel):
            continue
        units += 1
        body = strip_comments(sf.text, sf.ext)
        if sf.ext == ".py":
            body = _DOCSTRING.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), body)
        # Python's IGNORECASE also equates dotted and dotless I with ASCII I.
        # Case folding already maps the other ASCII special cases (ſ and K).
        folded = body.replace("İ", "i").replace("ı", "i").casefold()
        candidates = [pattern for fragment, pattern in patterns if fragment in folded]
        if not candidates:
            continue
        identifiers = list(machine_literal.finditer(body))
        is_package_manifest = os.path.basename(sf.rel) == "Package.swift" and re.search(r"\bimport\s+PackageDescription\b", body)
        package_identifier = re.compile(r'\b(?:name|targets|dependencies|path)\s*:\s*(?:\[[^\]]*)?"[^"\n]*$')
        for pat in candidates:
            # Case-insensitiv: package.json liefert oft klein, das JSX groß.
            # Gemeldet wird die TATSÄCHLICHE Schreibweise im Code, nicht die
            # gesuchte — sonst zeigt der Befund auf einen Text, der so nicht
            # dasteht.
            for m in pat.finditer(body):
                line_no = body.count("\n", 0, m.start()) + 1
                raw = sf.lines[line_no - 1] if line_no <= len(sf.lines) else ""
                if contract_ctx.search(raw):
                    continue
                # Entwicklerausgabe ist kein Anzeigepfad (Grundsatz C: Logs
                # gehören nicht in den Katalog). Geprüft wird der Aufruf, der
                # den Treffer UMSCHLIESST, nicht die ganze Zeile.
                line_start = body.rfind("\n", 0, m.start()) + 1
                # Direct path-component literals can contain Swift interpolation.
                # Bound this to the call before the brand, never the entire line.
                if sf.ext == ".swift" and re.search(
                    r'\.appendingPathComponent\(\s*"[^"\n]*$',
                    body[max(0, m.start() - 200):m.start()],
                ):
                    continue
                # Structured storage/path/CLI identifiers are technical literals.
                # An explicit display sink still makes the same literal visible.
                identifier = next((value for value in identifiers
                                   if value.start(1) <= m.start() < value.end(1)), None)
                if (identifier and sf.ext in (".py", ".swift", ".mjs", ".js", ".ts")
                        and not display_sink.search(body[max(0, identifier.start() - 200):identifier.start()])):
                    continue
                if dev_output.search(body[line_start:m.start()]):
                    continue
                # Kommentar innerhalb eines Literals (echte Kommentare entfernt
                # strip_comments vorher): ein Generator schreibt `/* Name */` in
                # pbxproj/C-Dateien. Ein `*/` vor dem Treffer schließt ihn wieder.
                segment = body[line_start:m.start()]
                if segment.rfind("/*") > segment.rfind("*/"):
                    continue
                if is_package_manifest and package_identifier.search(body[line_start:m.start()]):
                    continue
                # Der Prüfbereich ist die FUNDSTELLE, nicht die Zeile: direkt
                # vor dem Treffer ein Deklarations-Schlüsselwort heißt, dass
                # der Name ein Bezeichner ist und kein Anzeigetext.
                before = body[max(0, m.start() - 40): m.start()]
                if decl_before.search(before):
                    continue
                # Ein Bezeichner geht unmittelbar in einen Typ-/Aufrufkontext
                # über (Asset[], Asset.foo, Asset(...), Asset<T>). Ein '</'
                # dagegen ist ein SCHLIESSENDES Tag — also gerade der Beweis,
                # dass der Name Anzeigetext ist. Die Gegenprobe hat genau das
                # gefunden: '</h1>' blockte den echten Befund weg.
                after = body[m.end(): m.end() + 2]
                if re.match(r"[\w.\[(]", after) or re.match(r"<[^/]", after):
                    continue
                findings.append(Finding(
                    check_id="brand.hardcoded_in_display",
                    severity=Severity.ERROR,
                    message=f"Markenname '{m.group(0)}' steht wörtlich im Anzeigepfad.",
                    file=sf.rel, line=line_no, evidence=snippet(raw),
                    fix="Aus der Brand-Einzelquelle beziehen (Modul ohne "
                        "Umgebungsabhängigkeiten) oder als Platzhalter {brand} "
                        "in den Textkatalog legen.",
                    guideline="CLAUDE.md § Grundsatz A",
                ))
    return result_for("brand.hardcoded_in_display", title, findings, units)


_PROMO_PATH = re.compile(r"(?:^|/)(?:marketing|press|screenshots?|proposals?|entw(?:ü|ue)rfe)/", re.IGNORECASE)


@register(
    "brand.derived_asset_named_after_brand",
    "Abgeleitete Datei trägt den Markennamen im Dateinamen",
    severity=Severity.INFO,
    guideline="CLAUDE.md § Grundsatz A — abgeleitete Dateien generisch benennen",
    self_tests=[
        SelfTestCase(
            name="Asset traegt Markennamen",
            files={"package.json": '{"name": "acme-web"}', "public/acme-logo.png": "x"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="generisch benannt",
            files={"package.json": '{"name": "acme-web"}', "public/wordmark.png": "x"},
            expect=Status.PASS,
        ),
    ],
)
def check_brand_asset_names(ctx: Context) -> CheckResult:
    title = "Abgeleitete Datei trägt den Markennamen im Dateinamen"
    brands = _brand_candidates(ctx)
    if not brands:
        return unmeasured("brand.derived_asset_named_after_brand", title,
                          "Kein Markenname ermittelbar.")
    asset_exts = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".ico", ".icns", ".pdf"}
    findings: list[Finding] = []
    units = 0
    for sf in ctx.all_files():
        # Bildschirmfotos, Entwürfe und Werbematerial liefert niemand aus; beim Rebranding
        # entstehen sie neu (5 von 6 Stichproben, 26.12.2026).
        if sf.ext not in asset_exts or NON_PRODUCT_PATH.search(sf.rel) or _PROMO_PATH.search(sf.rel):
            continue
        units += 1
        base = os.path.basename(sf.rel)
        for brand in brands:
            if brand_pattern(ctx, brand).search(base):
                findings.append(Finding(
                    check_id="brand.derived_asset_named_after_brand",
                    severity=Severity.INFO,
                    message=f"'{base}' trägt den Markennamen im Dateinamen.",
                    file=sf.rel,
                    fix="Generisch benennen (wordmark.png, icon-512.png), damit "
                        "beim Rebranding nur die Vorlage getauscht wird.",
                    guideline="CLAUDE.md § Grundsatz A",
                ))
                break
    return result_for("brand.derived_asset_named_after_brand", title, findings,
                      units, "Asset-Dateien")
