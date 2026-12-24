"""Apple release: App Store requirements per app target.

Split from the original checks/apple_release.py; background and
shared helpers in _release_common.py.
"""

from __future__ import annotations

import json
import os

from ruttla.core import (
    CheckResult,
    Context,
    Finding,
    register,
    result_for,
    SelfTestCase,
    Severity,
    Status,
    to_posix,
    unmeasured,
)

from ._release_common import (
    _app_target_projects,
    _BROKEN_IDENTITY_PLIST,
    _BROKEN_SIGNING,
    _CATALOG_PROJECT,
    _COMPLETE_CATALOG,
    _HEALTHY_IDENTITY_PLIST,
    _HEALTHY_SIGNING,
    _IDENTITY_PROJECT,
    _INCOMPLETE_CATALOG,
    _IOS_SANDBOX_PROJECT,
    _plist_for_configuration,
    _project_fixture,
    _read_plist,
    _SANDBOX_MISSING,
    _SANDBOX_ON,
    _SANDBOX_PROJECT,
    _SANDBOX_SETTING_PROJECT,
    _setting,
    _walk_files,
    PLATFORM,
)


@register(
    "apple.release.app_category_missing",
    "App-Target ohne LSApplicationCategoryType",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="Apple: LSApplicationCategoryType (Information Property List)",
    # Weich ohne Profil: der Schlüssel ist nur im Mac App Store Pflicht. Eine per
    # Developer ID verteilte Mac-App braucht ihn nicht; iOS-Targets zählen nicht.
    self_tests=[
        SelfTestCase(
            name="gesund: Kategorie in der Info.plist",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT,
                   "App/Info.plist": _HEALTHY_IDENTITY_PLIST},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: Kategorie als INFOPLIST_KEY im Target",
            files={"P.xcodeproj/project.pbxproj": _project_fixture(
                SDKROOT="macosx",
                INFOPLIST_KEY_LSApplicationCategoryType="public.app-category.utilities",
                PRODUCT_BUNDLE_IDENTIFIER="com.example.App")},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="nicht gemessen: iOS-App braucht den Schlüssel nicht",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT.replace("macosx", "iphoneos"),
                   "App/Info.plist": _BROKEN_IDENTITY_PLIST},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="negativ: weder Plist-Key noch Build-Setting",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT,
                   "App/Info.plist": _BROKEN_IDENTITY_PLIST},
            expect=Status.FAIL,
            expect_finding_contains="LSApplicationCategoryType",
        ),
        SelfTestCase(
            # Xcode erzeugt die Info.plist erst beim Build. Die Quelle kann
            # die Angabe nicht enthalten, also ist sie nicht gemessen — ein
            # PASS wäre hier eine falsch grüne Zusage.
            name="nicht gemessen: Info.plist wird generiert",
            files={"P.xcodeproj/project.pbxproj": _project_fixture(
                SDKROOT="macosx",
                GENERATE_INFOPLIST_FILE="YES",
                INFOPLIST_FILE="App/Info.plist",
                PRODUCT_BUNDLE_IDENTIFIER="com.example.App")},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_app_category(ctx: Context) -> CheckResult:
    """App Store Connect lehnt einen Upload ohne App-Kategorie ab.

    Gemessen wird die Eigenschaft 'die Kategorie erreicht das gebaute Bundle',
    nicht eine bestimmte Bauform: Xcode erlaubt sie als Schlüssel in der
    Info.plist ODER als INFOPLIST_KEY_* im Target. Beide Wege sind gültig,
    ein Gate, das nur einen verlangt, verbietet den anderen.

    Belegt am 2026-09-22 (reale macOS-App): Im Target unter Identity war 'App Category'
    leer und der Schlüssel fehlte im Custom macOS Application Target
    Properties. Der lokale Build war grün, Apple meldete den Fehler erst
    nach dem Upload.
    """
    check_id = "apple.release.app_category_missing"
    title = "App-Target ohne LSApplicationCategoryType"
    projects = _app_target_projects(ctx)
    if not projects:
        return unmeasured(check_id, title, "Kein .xcodeproj gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    unresolved = 0
    for project, rel, configs in projects:
        if not configs:
            continue
        for config in configs:
            if not config["resolved"]:
                unresolved += 1
                continue
            if not config.get("macos"):
                continue
            examined += 1
            setting = _setting(config["block"],
                               "INFOPLIST_KEY_LSApplicationCategoryType")
            if setting:
                continue
            plist_entry = _plist_for_configuration(ctx, project, config)
            if plist_entry is None:
                # Kein lesbarer Anzeigeort: bei GENERATE_INFOPLIST_FILE = YES
                # erzeugt Xcode die Datei erst beim Build, die Quelle enthält
                # sie nicht. Das ist NICHT GEMESSEN, nie bestanden — sonst
                # meldet der Check für genau die Projekte grün, deren Angabe
                # er gar nicht sehen kann (belegt an einer veröffentlichten iOS-App, 2026-09-22).
                unresolved += 1
                examined -= 1
                continue
            data = _read_plist(plist_entry[0])
            if data is None:
                unresolved += 1
                examined -= 1
                continue
            if str(data.get("LSApplicationCategoryType") or "").strip():
                continue
            findings.append(Finding(
                check_id=check_id, severity=Severity.ERROR,
                message=f"LSApplicationCategoryType fehlt für Target "
                        f"'{config['target']}' ({config['config']}).",
                file=plist_entry[1] if plist_entry else rel,
                fix="In Xcode unter Target > General > Identity eine App "
                    "Category wählen, oder LSApplicationCategoryType "
                    "(z. B. public.app-category.utilities) in die Info.plist "
                    "schreiben. App Store Connect lehnt den Upload sonst ab.",
                guideline="Apple: LSApplicationCategoryType",
            ))
    if examined == 0:
        return unmeasured(
            check_id, title,
            f"Keine auflösbare macOS-App-Konfiguration gefunden "
            f"({unresolved} nicht auflösbar).", PLATFORM)
    return result_for(check_id, title, findings, examined,
                      "App-Target-Konfigurationen", PLATFORM)


@register(
    "apple.release.display_name_missing",
    "App-Target ohne CFBundleDisplayName",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="Apple: CFBundleDisplayName (Information Property List)",
    self_tests=[
        SelfTestCase(
            name="gesund: Anzeigename in der Info.plist",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT,
                   "App/Info.plist": _HEALTHY_IDENTITY_PLIST},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: nur CFBundleName, kein Anzeigename",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT,
                   "App/Info.plist": _BROKEN_IDENTITY_PLIST},
            expect=Status.FAIL,
            expect_finding_contains="CFBundleDisplayName",
        ),
    ],
)
def check_display_name(ctx: Context) -> CheckResult:
    """Ohne CFBundleDisplayName zeigt der Finder den Dateinamen.

    Belegt am 2026-09-22 (reale macOS-App): Display Name war im Target unter Identity
    leer. Das bricht keinen Build — es fällt erst auf, wenn die App unter
    ihrem Produktnamen statt ihrem Markennamen im Dock steht.
    """
    check_id = "apple.release.display_name_missing"
    title = "App-Target ohne CFBundleDisplayName"
    projects = _app_target_projects(ctx)
    if not projects:
        return unmeasured(check_id, title, "Kein .xcodeproj gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    unresolved = 0
    for project, rel, configs in projects:
        for config in configs:
            if not config["resolved"]:
                unresolved += 1
                continue
            setting = _setting(config["block"],
                               "INFOPLIST_KEY_CFBundleDisplayName")
            if setting:
                examined += 1
                continue
            plist_entry = _plist_for_configuration(ctx, project, config)
            if plist_entry is None:
                unresolved += 1
                continue
            data = _read_plist(plist_entry[0])
            if data is None:
                unresolved += 1
                continue
            examined += 1
            value = str(data.get("CFBundleDisplayName") or "").strip()
            if value:
                continue
            findings.append(Finding(
                check_id=check_id, severity=Severity.WARNING,
                message=f"CFBundleDisplayName fehlt für Target "
                        f"'{config['target']}' ({config['config']}).",
                file=plist_entry[1],
                fix="CFBundleDisplayName in die Info.plist schreiben oder in "
                    "Xcode unter Target > General > Identity > Display Name "
                    "setzen. Ohne den Schlüssel zeigt macOS CFBundleName.",
                guideline="Apple: CFBundleDisplayName",
            ))
    if examined == 0:
        return unmeasured(
            check_id, title,
            f"Keine App-Target-Konfiguration mit auflösbarer Info.plist "
            f"({unresolved} nicht auflösbar).", PLATFORM)
    return result_for(check_id, title, findings, examined,
                      "App-Target-Konfigurationen", PLATFORM)


@register(
    "apple.release.signing_team_missing",
    "App-Target ohne DEVELOPMENT_TEAM",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="Apple: Distributing your app for beta testing and releases",
    self_tests=[
        SelfTestCase(
            name="gesund: Team im App-Target gesetzt",
            files={"P.xcodeproj/project.pbxproj": _HEALTHY_SIGNING},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: Team leer im App-Target",
            files={"P.xcodeproj/project.pbxproj": _BROKEN_SIGNING},
            expect=Status.FAIL,
            expect_finding_contains="DEVELOPMENT_TEAM",
        ),
    ],
)
def check_signing_team(ctx: Context) -> CheckResult:
    """DEVELOPMENT_TEAM muss im App-Target stehen, nicht irgendwo in der Datei.

    Der Prüfbereich ist die einzelne Target-Konfiguration. Das bestehende
    `apple.project_settings` sucht denselben Schlüssel mit einem dateiweiten
    re.search — bei einer realen macOS-App blieb es dadurch grün, obwohl das App-Target kein
    Team trug und die Signierung bei Apple scheiterte (2026-09-22).
    """
    check_id = "apple.release.signing_team_missing"
    title = "App-Target ohne DEVELOPMENT_TEAM"
    projects = _app_target_projects(ctx)
    if not projects:
        return unmeasured(check_id, title, "Kein .xcodeproj gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    unresolved = 0
    for _project, rel, configs in projects:
        for config in configs:
            if not config["resolved"]:
                unresolved += 1
                continue
            examined += 1
            team = _setting(config["block"], "DEVELOPMENT_TEAM")
            if team:
                continue
            reason = ("ist leer" if team == "" else "fehlt")
            findings.append(Finding(
                check_id=check_id, severity=Severity.WARNING,
                message=f"DEVELOPMENT_TEAM {reason} in Target "
                        f"'{config['target']}' ({config['config']}).",
                file=rel,
                fix="In Xcode unter Target > Signing & Capabilities das Team "
                    "wählen. Ohne Team schlägt die Distributionssignierung "
                    "fehl; ein lokaler Debug-Build bleibt davon unberührt.",
                guideline="Apple: Distributing your app",
            ))
    if examined == 0:
        return unmeasured(
            check_id, title,
            f"Keine auflösbare App-Target-Konfiguration gefunden "
            f"({unresolved} nicht auflösbar).", PLATFORM)
    return result_for(check_id, title, findings, examined,
                      "App-Target-Konfigurationen", PLATFORM)


@register(
    "apple.release.app_sandbox_missing",
    "macOS-App ohne App-Sandbox-Entitlement",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="Apple: com.apple.security.app-sandbox (App Sandbox Entitlement)",
    # Weich ohne Profil: Pflicht ist die Sandbox nur im Mac App Store. Eine per
    # Developer ID notarisierte App darf ohne sie ausgeliefert werden.
    self_tests=[
        SelfTestCase(
            name="gesund: Sandbox aktiviert",
            files={"P.xcodeproj/project.pbxproj": _SANDBOX_PROJECT,
                   "App/App.entitlements": _SANDBOX_ON},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: Entitlements ohne app-sandbox",
            files={"P.xcodeproj/project.pbxproj": _SANDBOX_PROJECT,
                   "App/App.entitlements": _SANDBOX_MISSING},
            expect=Status.FAIL,
            expect_finding_contains="app-sandbox",
        ),
        SelfTestCase(
            name="gesund: Sandbox per Build-Setting ENABLE_APP_SANDBOX",
            files={"P.xcodeproj/project.pbxproj": _SANDBOX_SETTING_PROJECT,
                   "App/App.entitlements": _SANDBOX_MISSING},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: iOS-Target ohne Sandbox-Schlüssel",
            files={"P.xcodeproj/project.pbxproj": _IOS_SANDBOX_PROJECT,
                   "App/App.entitlements": _SANDBOX_MISSING},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_app_sandbox(ctx: Context) -> CheckResult:
    """App Review verlangt com.apple.security.app-sandbox für jede Mac-App.

    Gemessen wird der Wert im Entitlement, nicht die Existenz der Datei: eine
    Entitlements-Datei mit Sandbox-Unterschlüsseln, aber ohne den
    Sandbox-Schalter selbst, sieht vollständig aus und ist es nicht.

    Belegt am 2026-09-22 (reale macOS-App): Die Datei trug
    com.apple.security.network.client und files.user-selected.read-write,
    aber nicht com.apple.security.app-sandbox. Unter Signing & Capabilities
    fehlte die Capability 'App Sandbox' deshalb ganz.
    """
    check_id = "apple.release.app_sandbox_missing"
    title = "macOS-App ohne App-Sandbox-Entitlement"
    projects = _app_target_projects(ctx)
    if not projects:
        return unmeasured(check_id, title, "Kein .xcodeproj gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    unresolved = 0
    seen: set[str] = set()
    for project, rel, configs in projects:
        for config in configs:
            if not config["resolved"]:
                unresolved += 1
                continue
            # Die Regel gilt für macOS. Ein iOS-Target sandboxt implizit und
            # trägt den Schlüssel nicht — dort wäre der Befund falsch positiv.
            if not config.get("macos"):
                continue
            # Seit Xcode 15 fügt ENABLE_APP_SANDBOX = YES das Entitlement beim
            # Signieren selbst ein; die Datei trägt es dann nicht (eine App, live
            # im Mac App Store, meldete hier sonst einen harten Fehlbefund).
            if _setting(config["block"], "ENABLE_APP_SANDBOX") == "YES":
                examined += 1
                continue
            raw = _setting(config["block"], "CODE_SIGN_ENTITLEMENTS")
            if not raw or "$(" in raw:
                unresolved += 1
                continue
            path = os.path.normpath(os.path.join(os.path.dirname(project), raw))
            if not os.path.isfile(path):
                findings.append(Finding(
                    check_id=check_id, severity=Severity.ERROR,
                    message=f"CODE_SIGN_ENTITLEMENTS zeigt auf '{raw}', "
                            f"die Datei fehlt.",
                    file=rel,
                    fix="Pfad korrigieren oder die Entitlements-Datei anlegen.",
                ))
                examined += 1
                continue
            entitlements_rel = to_posix(os.path.relpath(path, ctx.root))
            if entitlements_rel in seen:
                continue
            seen.add(entitlements_rel)
            data = _read_plist(path)
            if data is None:
                unresolved += 1
                continue
            examined += 1
            if data.get("com.apple.security.app-sandbox") is True:
                continue
            present = "com.apple.security.app-sandbox" in data
            message = ("com.apple.security.app-sandbox steht auf "
                       f"{data.get('com.apple.security.app-sandbox')!r}."
                       if present else
                       "com.apple.security.app-sandbox fehlt im Entitlement.")
            findings.append(Finding(
                check_id=check_id, severity=Severity.ERROR,
                message=message,
                file=entitlements_rel,
                fix="In Xcode unter Signing & Capabilities die Capability "
                    "'App Sandbox' hinzufügen, oder "
                    "com.apple.security.app-sandbox = true in die "
                    "Entitlements schreiben. App Review verlangt sie für "
                    "jede Mac-App-Store-App.",
                guideline="Apple: App Sandbox Entitlement",
            ))
    if examined == 0:
        return unmeasured(
            check_id, title,
            f"Keine macOS-App-Konfiguration mit auflösbarer "
            f"Entitlements-Datei ({unresolved} nicht auflösbar).", PLATFORM)
    return result_for(check_id, title, findings, examined,
                      "Entitlements-Dateien", PLATFORM)


@register(
    "apple.release.xcstrings_incomplete",
    "String Catalog hat unübersetzte Schlüssel",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="Apple: Localizing and varying text with a string catalog",
    self_tests=[
        SelfTestCase(
            name="gesund: alle Sprachen vollständig",
            files={"P.xcodeproj/project.pbxproj": _CATALOG_PROJECT,
                   "App/Localizable.xcstrings": _COMPLETE_CATALOG},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: ein Schlüssel ohne englische Übersetzung",
            files={"P.xcodeproj/project.pbxproj": _CATALOG_PROJECT,
                   "App/Localizable.xcstrings": _INCOMPLETE_CATALOG},
            expect=Status.FAIL,
            expect_finding_contains="en",
        ),
    ],
)
def check_xcstrings_complete(ctx: Context) -> CheckResult:
    """Ein halb gepflegter Katalog sieht aus wie eine Quelle und ist keine.

    Der Prüfgegenstand ist der Kandidat: gezählt werden alle Schlüssel des
    Katalogs, nicht nur die Lücken. Die erwarteten Sprachen werden aus dem
    Katalog selbst abgeleitet (jede Sprache, die irgendein Schlüssel trägt) —
    eine gepflegte Sprachliste im Gate wäre die zweite Liste.

    Belegt am 2026-09-22 (reale macOS-App): Der Katalog wuchs von 27 auf 52 Schlüssel,
    47 davon blieben in mindestens einer Sprache unübersetzt. In der App war
    die Oberfläche dadurch nur teilweise lokalisiert.
    """
    check_id = "apple.release.xcstrings_incomplete"
    title = "String Catalog hat unübersetzte Schlüssel"
    candidates = [(path, rel) for path, rel in _walk_files(ctx)
                  if rel.endswith(".xcstrings")]
    if not candidates:
        return unmeasured(check_id, title,
                          "Kein .xcstrings-Katalog gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    unreadable = 0
    for path, rel in candidates:
        try:
            with open(path, "rb") as handle:
                data = json.load(handle)
        except Exception:
            # Syntaxfehler meldet apple.release.xcstrings_json; hier wäre er
            # ein zweiter Befund für dieselbe Ursache.
            unreadable += 1
            continue
        if not isinstance(data, dict):
            unreadable += 1
            continue
        strings = data.get("strings")
        if not isinstance(strings, dict) or not strings:
            continue

        expected: set[str] = set()
        source = str(data.get("sourceLanguage") or "").strip()
        if source:
            expected.add(source)
        for entry in strings.values():
            if isinstance(entry, dict):
                localizations = entry.get("localizations")
                if isinstance(localizations, dict):
                    expected |= set(localizations.keys())
        if len(expected) < 2:
            # Einsprachiger Katalog: es gibt keine Lücke zu messen.
            continue

        incomplete: list[tuple[str, list[str]]] = []
        for key, entry in strings.items():
            if not isinstance(entry, dict):
                continue
            examined += 1
            # Ein Schlüssel, der ausdrücklich nicht übersetzt werden soll,
            # ist kein Befund — das ist Apples eigener Schalter dafür.
            if entry.get("shouldTranslate") is False:
                continue
            localizations = entry.get("localizations")
            localizations = localizations if isinstance(localizations, dict) else {}
            missing: list[str] = []
            for language in sorted(expected):
                unit = localizations.get(language)
                if not isinstance(unit, dict):
                    # Der Quellsprache darf der Eintrag fehlen: dann ist der
                    # Schlüssel selbst der Text.
                    if language != source:
                        missing.append(language)
                    continue
                state = str(
                    (unit.get("stringUnit") or {}).get("state") or ""
                ).strip()
                if state in {"needs_review", "new", "stale"}:
                    missing.append(language)
            if missing:
                incomplete.append((key, missing))

        if incomplete:
            languages = sorted({lang for _key, langs in incomplete
                                for lang in langs})
            preview = ", ".join(repr(key[:40]) for key, _ in incomplete[:3])
            findings.append(Finding(
                check_id=check_id, severity=Severity.WARNING,
                message=f"{len(incomplete)} von {len(strings)} Schlüsseln "
                        f"unvollständig ({', '.join(languages)}): {preview}"
                        f"{' …' if len(incomplete) > 3 else ''}.",
                file=rel,
                fix="Katalog in Xcode öffnen und die offenen Sprachen füllen, "
                    "oder shouldTranslate=false setzen, wo Absicht. Eine "
                    "halb gefüllte Sprache wirkt im UI wie ein Bug.",
                guideline="Apple: String Catalogs",
            ))
    if examined == 0:
        return unmeasured(
            check_id, title,
            f"Kein mehrsprachiger Katalog mit Schlüsseln gefunden "
            f"({unreadable} nicht lesbar).", PLATFORM)
    return result_for(check_id, title, findings, examined,
                      "Katalogschlüssel", PLATFORM)


_ENCRYPTION_DECLARED_PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleDisplayName</key><string>SampleMac</string>
  <key>ITSAppUsesNonExemptEncryption</key><false/>
</dict></plist>
"""


@register(
    "apple.release.export_compliance_missing",
    "App-Target ohne ITSAppUsesNonExemptEncryption",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="Apple: ITSAppUsesNonExemptEncryption (Information Property List)",
    self_tests=[
        SelfTestCase(
            # Der Wert NO ist die häufigste gültige Angabe. Ein Check, der
            # auf Wahrheitswert statt auf Vorhandensein prüft, meldet genau
            # sie als fehlend.
            name="gesund: Schlüssel mit false in der Info.plist",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT,
                   "App/Info.plist": _ENCRYPTION_DECLARED_PLIST},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="gesund: Schlüssel als INFOPLIST_KEY im Target",
            files={"P.xcodeproj/project.pbxproj": _project_fixture(
                INFOPLIST_KEY_ITSAppUsesNonExemptEncryption="NO",
                GENERATE_INFOPLIST_FILE="YES",
                PRODUCT_BUNDLE_IDENTIFIER="com.example.App")},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: Info.plist ohne Exportangabe",
            files={"P.xcodeproj/project.pbxproj": _IDENTITY_PROJECT,
                   "App/Info.plist": _HEALTHY_IDENTITY_PLIST},
            expect=Status.FAIL,
            expect_finding_contains="ITSAppUsesNonExemptEncryption",
        ),
        SelfTestCase(
            name="nicht gemessen: Info.plist wird generiert",
            files={"P.xcodeproj/project.pbxproj": _project_fixture(
                GENERATE_INFOPLIST_FILE="YES",
                INFOPLIST_FILE="App/Info.plist",
                PRODUCT_BUNDLE_IDENTIFIER="com.example.App")},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_export_compliance(ctx: Context) -> CheckResult:
    """Ohne Exportangabe hängt jeder Build in App Store Connect fest.

    Belegt am 2026-09-23 (reale macOS-App, Store-Release): Der Build stand
    nach dem Upload auf 'Missing Compliance' und musste je Build per API
    oder Klick freigegeben werden, bevor er einer Version zugeordnet werden
    konnte. Der Schlüssel im Bundle erledigt das einmal für alle Builds.
    Gemessen wird das Vorhandensein, nicht der Wert: NO ist gültig.
    """
    check_id = "apple.release.export_compliance_missing"
    title = "App-Target ohne ITSAppUsesNonExemptEncryption"
    projects = _app_target_projects(ctx)
    if not projects:
        return unmeasured(check_id, title, "Kein .xcodeproj gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    unresolved = 0
    for project, rel, configs in projects:
        for config in configs:
            if not config["resolved"]:
                unresolved += 1
                continue
            if _setting(config["block"],
                        "INFOPLIST_KEY_ITSAppUsesNonExemptEncryption"):
                examined += 1
                continue
            plist_entry = _plist_for_configuration(ctx, project, config)
            if plist_entry is None:
                unresolved += 1
                continue
            data = _read_plist(plist_entry[0])
            if data is None:
                unresolved += 1
                continue
            examined += 1
            if "ITSAppUsesNonExemptEncryption" in data:
                continue
            findings.append(Finding(
                check_id=check_id, severity=Severity.WARNING,
                message=f"ITSAppUsesNonExemptEncryption fehlt für Target "
                        f"'{config['target']}' ({config['config']}).",
                file=plist_entry[1],
                fix="ITSAppUsesNonExemptEncryption in die Info.plist schreiben "
                    "(NO, wenn nur Apple-Standardverschlüsselung wie HTTPS "
                    "genutzt wird). Sonst steht jeder Build in App Store "
                    "Connect auf 'Missing Compliance'.",
                guideline="Apple: ITSAppUsesNonExemptEncryption",
            ))
    if examined == 0:
        return unmeasured(
            check_id, title,
            f"Keine App-Target-Konfiguration mit auflösbarer Info.plist "
            f"({unresolved} nicht auflösbar).", PLATFORM)
    return result_for(check_id, title, findings, examined,
                      "App-Target-Konfigurationen", PLATFORM)


def _is_capacitor_project(ctx: Context, project: str) -> bool:
    """Capacitor erkannt an der Bauform der Hülle, nicht am Pfadnamen:
    eine capacitor.config.* im Wurzelverzeichnis oder das von der CLI
    erzeugte Paket CapApp-SPM / die capacitor.config.json neben dem Projekt."""
    for name in ("capacitor.config.ts", "capacitor.config.json", "capacitor.config.js"):
        if os.path.isfile(os.path.join(ctx.root, name)):
            return True
    parent = os.path.dirname(project)
    return (os.path.isdir(os.path.join(parent, "CapApp-SPM"))
            or os.path.isfile(os.path.join(parent, "App", "capacitor.config.json")))


@register(
    "apple.release.capacitor_display_name_setting_missing",
    "Capacitor-App ohne INFOPLIST_KEY_CFBundleDisplayName im App-Target",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 15 (Anzeigename als Build-Einstellung)",
    self_tests=[
        SelfTestCase(
            name="gesund: Capacitor-Projekt mit Anzeigename im Target",
            files={"capacitor.config.ts": "export default {};\n",
                   "ios/App/App.xcodeproj/project.pbxproj": _project_fixture(
                       INFOPLIST_KEY_CFBundleDisplayName="ExampleApp",
                       PRODUCT_BUNDLE_IDENTIFIER="de.example.app")},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: Capacitor-Projekt ohne Anzeigename im Target",
            files={"capacitor.config.ts": "export default {};\n",
                   "ios/App/App.xcodeproj/project.pbxproj": _project_fixture(
                       PRODUCT_BUNDLE_IDENTIFIER="de.example.app")},
            expect=Status.FAIL,
            expect_finding_contains="INFOPLIST_KEY_CFBundleDisplayName",
        ),
        SelfTestCase(
            name="negativ: Anzeigename leer",
            files={"ios/App/CapApp-SPM/Package.swift": "// capacitor\n",
                   "ios/App/App.xcodeproj/project.pbxproj": _project_fixture(
                       INFOPLIST_KEY_CFBundleDisplayName='""',
                       PRODUCT_BUNDLE_IDENTIFIER="de.example.app")},
            expect=Status.FAIL,
            expect_finding_contains="leer",
        ),
        SelfTestCase(
            name="kein Capacitor-Projekt: nicht gemessen statt Befund",
            files={"P.xcodeproj/project.pbxproj": _project_fixture(
                PRODUCT_BUNDLE_IDENTIFIER="com.example.App")},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_capacitor_display_name_setting(ctx: Context) -> CheckResult:
    """In Capacitor-Apps muss der Anzeigename als Build-Einstellung stehen.

    Belegt am 2026-11-11 (Capacitor-App, Capacitor 8.6): die Vorlage schreibt
    CFBundleDisplayName nur in die Info.plist, die Build-Einstellung
    INFOPLIST_KEY_CFBundleDisplayName fehlt. Erst mit ihr lief „Distribute
    App“ in Xcode durch (Nutzerbefund beim ersten Upload). Der Prüfbereich
    ist jede Konfiguration des App-Targets, nicht die Projektdatei.
    """
    check_id = "apple.release.capacitor_display_name_setting_missing"
    title = "Capacitor-App ohne INFOPLIST_KEY_CFBundleDisplayName im App-Target"
    projects = [entry for entry in _app_target_projects(ctx) if _is_capacitor_project(ctx, entry[0])]
    if not projects:
        return unmeasured(check_id, title, "Kein Capacitor-Xcode-Projekt gefunden.", PLATFORM)

    findings: list[Finding] = []
    examined = 0
    for _project, rel, configs in projects:
        for config in configs:
            examined += 1
            value = _setting(config["block"], "INFOPLIST_KEY_CFBundleDisplayName")
            if value:
                continue
            reason = "ist leer" if value == "" else "fehlt"
            findings.append(Finding(
                check_id=check_id, severity=Severity.ERROR,
                message=f"INFOPLIST_KEY_CFBundleDisplayName {reason} in Target "
                        f"'{config['target']}' ({config['config']}).",
                file=rel,
                fix="In jede Konfiguration des App-Targets "
                    "`INFOPLIST_KEY_CFBundleDisplayName = <App-Name>;` schreiben "
                    "(Xcode: Target > General > Display Name), Wert gleich dem "
                    "Markennamen der Brand-Quelle.",
                guideline="CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 15",
            ))
    if examined == 0:
        return unmeasured(check_id, title, "Keine App-Target-Konfiguration gefunden.", PLATFORM)
    return result_for(check_id, title, findings, examined, "App-Target-Konfigurationen", PLATFORM)
