"""Universal: Schutzmaßnahmen für Apps, in denen Nutzer Bilder per KI erzeugen.

Gemessen wird am Quelltext der ausgelieferten App und ihrer Server-Funktionen:
ein Aufruf einer Bild-Erzeugung ohne eigene Inhaltsprüfung oder ohne Meldeweg.
Python statt TOML, weil die Aussage über mehrere Dateien geht („nirgends im
Projekt“) und eine Zeilenregel das Fehlen nicht sehen kann.
"""

from __future__ import annotations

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

_CODE = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".swift", ".kt", ".dart", ".py")

# Merkmal einer Store-App: Projektdatei einer Mobilplattform.
_STORE_APP = re.compile(
    r"(?:^|/)(?:capacitor\.config\.(?:ts|js|json)|project\.pbxproj|AndroidManifest\.xml)$")

# Werkzeuge, die Assets für die Entwickler erzeugen, sind kein Nutzerweg.
_TOOLING = re.compile(
    r"(?:^|/)(?:scripts?|tools?|gates?|tests?|__tests__|docs?|examples?|build|dist)/"
    r"|[._-](?:test|spec)\.\w+$", re.IGNORECASE)

_GENERATES = re.compile(
    r"/images/(?:generations|edits)\b"
    r"|\bimages\.(?:generate|edit)\s*\("
    r"|\bgemini-[\w.]+(?:-[\w.]+)*-image\b"
    r"|\bimagen-\d")

_FILTERS = re.compile(
    r"/v1/moderations\b|\bmoderations\.create\s*\(|\bomni-moderation-"
    r"|\bcontentsafety/|\bDetectModerationLabels|\bSAFE_SEARCH_DETECTION\b")

_REPORTS = re.compile(
    r"\breport_?(?:content|image|card|page|post|abuse|generation)\w*"
    r"|\b(?:content|card|image|page|abuse)_?reports?\b", re.IGNORECASE)

_CAPACITOR = {"capacitor.config.ts": "export default { appId: 'com.example.app' };\n"}
_GENERATE = ("export const draw = (prompt: string) =>\n"
             "  fetch('https://api.openai.com/v1/images/generations', { method: 'POST', body: prompt });\n")
_FILTER = ("export const check = (input: string) =>\n"
           "  fetch('https://api.openai.com/v1/moderations', { method: 'POST', body: input });\n")
_REPORT = "export const send = (db: any, id: string) => db.from('content_reports').insert({ id });\n"


@register(
    "store.ai_generation_safeguards_missing",
    "KI-Bilderzeugung in einer Store-App ohne Inhaltsprüfung oder Meldeweg",
    severity=Severity.WARNING,
    guideline="App Review Guidelines 1.2",
    references=(
        "https://developer.apple.com/app-store/review/guidelines/#user-generated-content",
        "https://developers.openai.com/api/docs/guides/moderation",
    ),
    self_tests=[
        SelfTestCase(
            name="Bilderzeugung ohne Inhaltsprüfung",
            files={**_CAPACITOR, "supabase/functions/studio/index.ts": _GENERATE, "src/report.ts": _REPORT},
            expect=Status.FAIL,
            expect_finding_contains="Inhaltsprüfung",
        ),
        SelfTestCase(
            name="Bilderzeugung ohne Meldeweg",
            files={**_CAPACITOR, "supabase/functions/studio/index.ts": _GENERATE + _FILTER},
            expect=Status.FAIL,
            expect_finding_contains="Meldeweg",
        ),
        SelfTestCase(
            name="Inhaltsprüfung nur im Kommentar",
            files={**_CAPACITOR, "src/report.ts": _REPORT,
                   "supabase/functions/studio/index.ts": "// später: /v1/moderations\n" + _GENERATE},
            expect=Status.FAIL,
            expect_finding_contains="Inhaltsprüfung",
        ),
        SelfTestCase(
            name="gesund: Inhaltsprüfung und Meldeweg vorhanden",
            files={**_CAPACITOR, "supabase/functions/studio/index.ts": _GENERATE,
                   "supabase/functions/_shared/filter.ts": _FILTER, "src/report.ts": _REPORT},
            expect=Status.PASS,
        ),
        SelfTestCase(
            # Belegt an App D (iOS): die Basis-URL steckt in einem Helfer.
            name="Endpunkt ohne Versionspräfix, Helfer trägt die Basis-URL",
            files={**_CAPACITOR, "src/report.ts": _REPORT,
                   "supabase/functions/proxy/index.ts":
                       "export const draw = (body: string) => openAI('/images/generations', { body });\n"},
            expect=Status.FAIL,
            expect_finding_contains="Inhaltsprüfung",
        ),
        SelfTestCase(
            name="nicht gemessen: Bilderzeugung nur im Asset-Werkzeug",
            files={**_CAPACITOR, "scripts/icons.ts": _GENERATE},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="nicht gemessen: Bilderzeugung ohne Store-App",
            files={"src/draw.ts": _GENERATE},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_ai_generation_safeguards(ctx: Context) -> CheckResult:
    """Apple nennt KI-Erzeugung in 1.2 ausdrücklich und verlangt Filter, Meldeweg, Sperre und Kontakt.

    Belegt am 22.12.2026 (App C (iOS)): Bilder aus Text und Foto, geschützt nur
    durch den Filter des Modellanbieters; Apple lehnte nach Guideline 1.2 ab.
    Nur Warnung: App D (iOS) kam im November 2026 mit Meldeweg, aber ohne
    eigene Inhaltsprüfung durch. Ob der Filter jeden Erzeugungsweg abdeckt und
    ob er wirkt, ist hier nicht messbar.
    """
    check_id = "store.ai_generation_safeguards_missing"
    title = "KI-Bilderzeugung in einer Store-App ohne Inhaltsprüfung oder Meldeweg"
    if not any(_STORE_APP.search(f.rel) for f in ctx.all_files()):
        return unmeasured(check_id, title, "Keine iOS- oder Android-App im Projekt.")
    source = None
    from_server = False
    filtered = reported = False
    examined = 0
    for sf in ctx.files(*_CODE):
        if _TOOLING.search(sf.rel):
            continue
        examined += 1
        code = strip_comments(sf.text, sf.ext)
        filtered = filtered or bool(_FILTERS.search(code))
        reported = reported or bool(_REPORTS.search(code))
        # Anker ist der Servercode, falls vorhanden: dort gehört der Filter hin.
        server = "functions/" in sf.rel
        hit = _GENERATES.search(code) if source is None or (server and not from_server) else None
        if hit:
            from_server = server
            line = code.count("\n", 0, hit.start()) + 1
            source = (sf.rel, line, snippet(hit.group(0)))
    if source is None:
        return unmeasured(check_id, title, "Kein Aufruf einer Bild-Erzeugung im App- oder Servercode.")
    rel, line, evidence = source
    findings = []
    if not filtered:
        findings.append(Finding(
            check_id=check_id, severity=Severity.WARNING, file=rel, line=line, evidence=evidence,
            message="Nutzer erzeugen Bilder, aber im Projekt gibt es keine eigene Inhaltsprüfung.",
            fix="Text und hochgeladene Bilder vor der Erzeugung prüfen, das Ergebnis danach; "
                "fällt die Prüfung aus, nichts erzeugen."))
    if not reported:
        findings.append(Finding(
            check_id=check_id, severity=Severity.WARNING, file=rel, line=line, evidence=evidence,
            message="Nutzer erzeugen Bilder, aber im Projekt gibt es keinen Meldeweg für anstößige Inhalte.",
            fix="Am erzeugten Inhalt „Inhalt melden“ mit Bestätigung anbieten und Meldungen bearbeiten."))
    return result_for(check_id, title, findings, examined, "Quelldateien")
