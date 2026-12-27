"""Apple: project, bundle and Info.plist consistency.

Split from the original checks/apple.py; background and
shared helpers in _common.py.
"""

from __future__ import annotations

import os
import ast
import plistlib
import re
import subprocess

from ruttla.core import (
    CheckResult,
    Context,
    failed,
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

from ._common import _MIN_LAST_UPGRADE_CHECK, _pbx_text, PLATFORM
from ._release_common import _pbx_objects_by_isa


def _unsigned_test_project(text: str) -> bool:
    text = strip_comments(text, ".swift")  # OpenStep has C-style comments.
    objects = _pbx_objects_by_isa(text)
    targets = objects.get("PBXNativeTarget", ())
    configurations = objects.get("XCBuildConfiguration", ())
    test_type = re.compile(r'\bproductType\s*=\s*"?com\.apple\.product-type\.bundle\.(?:unit-test|ui-testing)"?\s*;')
    return bool(targets and configurations) and all(test_type.search(body) for _, body in targets) and all(
        re.search(r'\bCODE_SIGNING_ALLOWED\s*=\s*NO\s*;', body)
        for _, body in configurations)


# ===========================================================================
# Xcode-Projektintegrität
# ===========================================================================

@register(
    "apple.bundle_id_mismatch",
    "CFBundleIdentifier in Info.plist weicht vom Projekt ab",
    platform=PLATFORM,
    severity_note=('`warning`, wenn die Plist nicht lesbar ist oder das Projekt nur eine Variable nennt: dann ist keine Abweichung bewiesen.'),
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § Buildort & Toolchain",
    self_tests=[
        SelfTestCase(
            name="Plist weicht ab",
            files={"P.xcodeproj/project.pbxproj": "PRODUCT_BUNDLE_IDENTIFIER = com.x.app;\n",
                   "App/Info.plist": "<?xml version=\"1.0\"?>\n<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n<plist version=\"1.0\"><dict><key>CFBundleIdentifier</key><string>com.y.anders</string></dict></plist>\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Plist dynamisch",
            files={"P.xcodeproj/project.pbxproj": "PRODUCT_BUNDLE_IDENTIFIER = com.x.app;\n",
                   "App/Info.plist": "<?xml version=\"1.0\"?>\n<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n<plist version=\"1.0\"><dict><key>CFBundleIdentifier</key><string>$(PRODUCT_BUNDLE_IDENTIFIER)</string><key>Extra</key><array><string>a</string></array></dict></plist>\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_bundle_id(ctx: Context) -> CheckResult:
    """Ein statischer CFBundleIdentifier, der in KEINER Build-Konfiguration
    vorkommt, ist der Fehler. Vorher wurde gegen jede ID einzeln verglichen —
    bei mehreren Targets war damit jede Plist automatisch rot."""
    title = "CFBundleIdentifier in Info.plist weicht vom Projekt ab"
    pbx = _pbx_text(ctx)
    if not pbx:
        return unmeasured("apple.bundle_id_mismatch", title,
                          "Kein .xcodeproj/project.pbxproj gefunden.", PLATFORM)
    content, _ = pbx
    ids = {
        b.strip().strip('"')
        for b in re.findall(r"PRODUCT_BUNDLE_IDENTIFIER\s*=\s*([^;]+);", content)
    }
    ids = {i for i in ids if i and not i.startswith("$")}

    plists = [sf for sf in ctx.all_files()
              if os.path.basename(sf.rel) == "Info.plist"]
    if not plists:
        return unmeasured("apple.bundle_id_mismatch", title,
                          "Keine Info.plist gefunden.", PLATFORM)
    findings: list[Finding] = []
    measured = 0
    for sf in plists:
        try:
            with open(sf.path, "rb") as fh:
                data = plistlib.load(fh)
        except Exception as exc:
            findings.append(Finding(
                check_id="apple.bundle_id_mismatch", severity=Severity.WARNING,
                message=f"Info.plist nicht lesbar: {exc}",
                file=sf.rel, fix="Plist-Syntax prüfen.",
            ))
            continue
        measured += 1
        raw_val = data.get("CFBundleIdentifier")
        if not isinstance(raw_val, str) or raw_val.startswith("$("):
            continue
        if ids and raw_val not in ids:
            findings.append(Finding(
                check_id="apple.bundle_id_mismatch", severity=Severity.ERROR,
                message=f"Info.plist hat '{raw_val}', das Projekt kennt "
                        f"{sorted(ids)}.",
                file=sf.rel,
                fix="Auf '$(PRODUCT_BUNDLE_IDENTIFIER)' umstellen — dann kann die "
                    "Plist nie mehr abweichen.",
                guideline="IOS_DEBUGGING_GUIDELINES.md",
            ))
        elif not ids:
            findings.append(Finding(
                check_id="apple.bundle_id_mismatch", severity=Severity.WARNING,
                message=f"Info.plist setzt '{raw_val}' statisch; im Projekt steht "
                        "nur eine Variable.",
                file=sf.rel,
                fix="Auf '$(PRODUCT_BUNDLE_IDENTIFIER)' umstellen.",
            ))
    if measured == 0:
        return unmeasured("apple.bundle_id_mismatch", title,
                          "Keine Info.plist lesbar.", PLATFORM)
    return result_for("apple.bundle_id_mismatch", title, findings, measured,
                      "Info.plist-Dateien", PLATFORM)


@register(
    "apple.project_settings",
    "Xcode-Projekteinstellungen unvollständig",
    platform=PLATFORM,
    severity_note=('`error` für einen String Catalog mit falschem Dateityp, weil er dann nicht übersetzt wird; `info` für einen alten LastUpgradeCheck.'),
    severity=Severity.WARNING,
    guideline="IOS_DEBUGGING_GUIDELINES.md",
    self_tests=[
        SelfTestCase(
            name="xcstrings falscher Typ",
            files={"P.xcodeproj/project.pbxproj": "TargetAttributes = {};\nDEVELOPMENT_TEAM = ABC;\n{ path = Localizable.xcstrings; lastKnownFileType = text.plist; };\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="alles gesetzt",
            files={"P.xcodeproj/project.pbxproj": "TargetAttributes = {};\nDEVELOPMENT_TEAM = ABC;\n{ path = Localizable.xcstrings; lastKnownFileType = text.json.xcstrings; };\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(name="gesund: explizit unsigniertes Testprojekt", files={
            "P.xcodeproj/project.pbxproj": 'TargetAttributes = {};\nobjects = {\nT = { isa = PBXNativeTarget; productType = "com.apple.product-type.bundle.unit-test"; };\nC = { isa = XCBuildConfiguration; buildSettings = { CODE_SIGNING_ALLOWED = NO; }; };\n};\n',
        }, expect=Status.PASS),
        SelfTestCase(name="defekt: App-Target braucht weiterhin Team", files={
            "P.xcodeproj/project.pbxproj": 'TargetAttributes = {};\nobjects = {\nT = { isa = PBXNativeTarget; productType = "com.apple.product-type.application"; };\nC = { isa = XCBuildConfiguration; buildSettings = { CODE_SIGNING_ALLOWED = NO; }; };\n};\n',
        }, expect=Status.FAIL),
        SelfTestCase(name="defekt: Signierflag nur im Kommentar", files={
            "P.xcodeproj/project.pbxproj": 'TargetAttributes = {};\nobjects = {\nT = { isa = PBXNativeTarget; productType = "com.apple.product-type.bundle.unit-test"; };\nC = { isa = XCBuildConfiguration; buildSettings = { /* CODE_SIGNING_ALLOWED = NO; */ }; };\n};\n',
        }, expect=Status.FAIL),
    ],
)
def check_project_settings(ctx: Context) -> CheckResult:
    title = "Xcode-Projekteinstellungen unvollständig"
    pbx = _pbx_text(ctx)
    if not pbx:
        return unmeasured("apple.project_settings", title,
                          "Kein .xcodeproj gefunden.", PLATFORM)
    content, rel = pbx
    findings: list[Finding] = []

    if "TargetAttributes" not in content:
        findings.append(Finding(
            check_id="apple.project_settings", severity=Severity.WARNING,
            message="TargetAttributes fehlt im PBXProject.",
            file=rel,
            fix="In Xcode einmal 'Update to recommended settings' ausführen.",
        ))
    if (not re.search(r"\bDEVELOPMENT_TEAM\b|\bDevelopmentTeam\b", content)
            and not _unsigned_test_project(content)):
        findings.append(Finding(
            check_id="apple.project_settings", severity=Severity.WARNING,
            message="DEVELOPMENT_TEAM fehlt — kann zu CodeSign-Fehlern führen.",
            file=rel,
            fix="Team in den Signing-Einstellungen setzen.",
        ))
    for luc in re.findall(r"LastUpgradeCheck\s*=\s*([^;]+);", content):
        val = luc.strip().strip('"')
        if val.isdigit() and int(val) < _MIN_LAST_UPGRADE_CHECK:
            findings.append(Finding(
                check_id="apple.project_settings", severity=Severity.INFO,
                message=f"LastUpgradeCheck ist {val} "
                        f"(empfohlen ab {_MIN_LAST_UPGRADE_CHECK}).",
                file=rel,
                fix="Xcode meldet sonst 'Update to recommended settings'.",
            ))
    # .xcstrings: falscher lastKnownFileType lässt die Validierung als
    # Property List scheitern.
    for m in re.finditer(r"\{([^}]*\.xcstrings[^}]*)\}", content):
        block = m.group(1)
        tm = re.search(r"lastKnownFileType\s*=\s*([^;]+);", block)
        if tm and tm.group(1).strip().strip('"') != "text.json.xcstrings":
            findings.append(Finding(
                check_id="apple.project_settings", severity=Severity.ERROR,
                message=f".xcstrings hat lastKnownFileType "
                        f"'{tm.group(1).strip()}' statt 'text.json.xcstrings'.",
                file=rel,
                fix="Typ korrigieren, sonst scheitert die Validierung als "
                    "Property List.",
            ))
    return result_for("apple.project_settings", title, findings, 1,
                      "Projektdateien", PLATFORM)


@register(
    "apple.privacy_usage_description_missing",
    "Zugriff auf geschützte Ressource ohne Usage-Description",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md",
    self_tests=[
        SelfTestCase(
            name="Kamera ohne Text",
            files={"App/Cam.swift": "import AVFoundation\nlet d = AVCaptureDevice.default(for: .video)\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="gesund: Eigenschaft camera ist kein Kamerazugriff",
            files={"App/Item.swift": "struct Exif {\n  let camera: String?\n  init(camera: String?) { self.camera = camera }\n}\nlet c = exif?.camera\nenum K: String, CodingKey { case camera }\nlet k = K.camera\nfunc f(_ c: KeyedDecodingContainer<K>) { _ = try? c.decode(String.self, forKey: .camera) }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Kamera mit Text nur in xcconfig",
            files={"App/Cam.swift": "import AVFoundation\nlet d = AVCaptureDevice.default(for: .video)\n",
                   "config/Brand.xcconfig": "INFOPLIST_KEY_NSCameraUsageDescription = Scan\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="negativ: Bildquelle .camera ohne Text",
            files={"App/Pick.swift": "import UIKit\nlet t: UIImagePickerController.SourceType = .camera\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Kamera mit Text",
            files={"App/Cam.swift": "import AVFoundation\nlet d = AVCaptureDevice.default(for: .video)\n",
                   "App/Info.plist": "<?xml version=\"1.0\"?>\n<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n<plist version=\"1.0\"><dict><key>NSCameraUsageDescription</key><string>Fuer Belege</string></dict></plist>\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="PhotosPicker braucht keine Freigabe",
            files={"V.swift": "import PhotosUI\nimport SwiftUI\nstruct V: View { @State var item: PhotosPickerItem?\n"
                              "  var body: some View { PhotosPicker(\"Foto\", selection: $item) } }\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_privacy_strings(ctx: Context) -> CheckResult:
    """Fehlt der Text, stürzt die App beim ersten Zugriff ab — und die
    App-Review lehnt sie ohnehin ab."""
    title = "Zugriff auf geschützte Ressource ohne Usage-Description"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.privacy_usage_description_missing", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)
    # PhotosPicker fehlt mit Absicht: Er läuft außerhalb der App und braucht keine Freigabe
    # (https://developer.apple.com/documentation/photokit/photospicker).
    needs = {
        # `.camera`/`.photoLibrary` nur als Bildquelle (`sourceType = .camera`):
        # `self.camera` und `forKey: .camera` sind EXIF-/Codable-Felder
        # (Fehlalarm in einer Foto-App, 2026-09-28).
        "NSCameraUsageDescription": (r"\bAVCaptureDevice\b|sourceType\s*[:=]\s*\.camera\b|UIImagePickerController", "Kamera"),
        "NSPhotoLibraryUsageDescription": (r"\bPHPhotoLibrary\b|sourceType\s*[:=]\s*\.photoLibrary\b", "Fotobibliothek"),
        "NSMicrophoneUsageDescription": (r"\bAVAudioRecorder\b|AVAudioSession.*record", "Mikrofon"),
        "NSLocationWhenInUseUsageDescription": (r"\bCLLocationManager\b", "Standort"),
        "NSContactsUsageDescription": (r"\bCNContactStore\b", "Kontakte"),
        "NSCalendarsUsageDescription": (r"\bEKEventStore\b", "Kalender"),
        "NSFaceIDUsageDescription": (r"\bLAContext\b", "Face ID"),
        "NSBluetoothAlwaysUsageDescription": (r"\bCBCentralManager\b", "Bluetooth"),
        "NSHealthShareUsageDescription": (r"\bHKHealthStore\b", "Health"),
    }
    all_swift = "\n".join(strip_comments(sf.text, sf.ext) for sf in swift)
    plist_keys: set[str] = set()
    plists = [sf for sf in ctx.all_files()
              if os.path.basename(sf.rel) == "Info.plist"]
    for sf in plists:
        try:
            with open(sf.path, "rb") as fh:
                plist_keys |= set(plistlib.load(fh).keys())
        except Exception:
            pass
    # Alle Projektdateien: Liegt neben der .xcodeproj ein zweites Projekt oder eine Kopie, stand
    # der Schlüssel nur in der nicht gelesenen Datei (Stichprobe vom 26.12.2026).
    pbx_content = "\n".join(sf.text for sf in ctx.files_named("project.pbxproj"))
    # Build-Settings aus .xcconfig-Dateien zählen wie solche im pbxproj
    # (Lichtla, 2026-12-09: Schlüssel standen nur in Brand.generated.xcconfig).
    pbx_content += "\n".join(sf.text for sf in ctx.all_files() if sf.rel.endswith(".xcconfig"))

    findings: list[Finding] = []
    for key, (pat, label) in needs.items():
        if not re.search(pat, all_swift):
            continue
        # Generierte Plists tragen den Schlüssel als INFOPLIST_KEY_* im pbxproj.
        if key in plist_keys or f"INFOPLIST_KEY_{key}" in pbx_content:
            continue
        loc = next(
            ((sf.rel, i) for sf in swift
             for i, ln in enumerate(sf.lines, 1) if re.search(pat, ln)),
            (None, None),
        )
        findings.append(Finding(
            check_id="apple.privacy_usage_description_missing",
            severity=Severity.ERROR,
            message=f"{label} wird genutzt, aber {key} fehlt.",
            file=loc[0], line=loc[1],
            fix=f"{key} in die Info.plist (oder als INFOPLIST_KEY_{key} in die "
                "Build-Settings) eintragen — sonst stürzt die App beim ersten "
                "Zugriff ab.",
        ))
    return result_for("apple.privacy_usage_description_missing", title, findings,
                      len(needs), "geprüfte Berechtigungen", PLATFORM)


@register(
    "apple.empty_usage_description",
    "Leerer Privacy-String (NS*UsageDescription) in Info.plist (bricht Xcode-Build ab)",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § Privacy Keys",
    self_tests=[
        SelfTestCase(
            name="Leere Kamera-Beschreibung",
            files={
                "App/Info.plist": (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<plist version="1.0"><dict>\n'
                    '<key>NSCameraUsageDescription</key>\n'
                    '<string></string>\n'
                    '</dict></plist>\n'
                )
            },
            expect=Status.FAIL,
            expect_finding_contains="NSCameraUsageDescription",
        ),
        SelfTestCase(
            name="Gültige Kamera-Beschreibung",
            files={
                "App/Info.plist": (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<plist version="1.0"><dict>\n'
                    '<key>NSCameraUsageDescription</key>\n'
                    '<string>Wird für Belege benötigt.</string>\n'
                    '</dict></plist>\n'
                )
            },
            expect=Status.PASS,
        ),
    ],
)
def check_empty_usage_description(ctx: Context) -> CheckResult:
    """Xcode und App Store Connect verlangen, dass jede deklarierte Usage-Description
    einen nicht-leeren Begründungstext enthält. Leere Strings brechen den Build sofort ab."""
    title = "Leerer Privacy-String (NS*UsageDescription) in Info.plist"
    plists = [sf for sf in ctx.all_files() if sf.rel.endswith(".plist") or sf.rel.endswith("-Info.plist")]
    if not plists:
        return unmeasured("apple.empty_usage_description", title,
                          "Keine Info.plist-Dateien gefunden.", PLATFORM)

    key_pat = re.compile(r"<key>(NS[A-Za-z0-9]+UsageDescription)</key>")
    val_pat = re.compile(r"<string>([^<]*)</string>")

    findings: list[Finding] = []
    measured = 0

    for pf in plists:
        for idx, line in enumerate(pf.lines):
            km = key_pat.search(line)
            if not km:
                continue
            key_name = km.group(1)
            measured += 1

            # Nächste Zeile nach <string> absuchen
            for off in range(idx + 1, min(len(pf.lines), idx + 4)):
                nxt = pf.lines[off]
                vm = val_pat.search(nxt)
                if vm:
                    val_str = vm.group(1).strip()
                    if not val_str:
                        findings.append(Finding(
                            check_id="apple.empty_usage_description",
                            severity=Severity.ERROR,
                            message=f"'{key_name}' ist leer — Xcode bricht mit 'must be a non-empty string' ab.",
                            file=pf.rel,
                            line=off + 1,
                            evidence=snippet(nxt),
                            fix=f"Einen aussagekräftigen Text in <string> eintragen oder den Key '{key_name}' ganz entfernen, wenn die Berechtigung nicht benötigt wird.",
                            guideline="IOS_DEBUGGING_GUIDELINES.md § Privacy Keys",
                        ))
                    break

    if measured == 0:
        return unmeasured("apple.empty_usage_description", title,
                          "Keine Usage-Descriptions in Plist-Dateien gefunden.", PLATFORM)
    return result_for("apple.empty_usage_description", title, findings, measured,
                      "Usage-Descriptions", PLATFORM)


@register(
    "apple.automatic_signing_distribution_conflict",
    "Automatisches Signing mit festem 'Apple Distribution' (bricht lokalen Xcode-Build ab)",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § Signing",
    self_tests=[
        SelfTestCase(
            name="Konflikt Automatic Signing mit Apple Distribution",
            files={
                "App.xcodeproj/project.pbxproj": (
                    "buildSettings = {\n"
                    '    CODE_SIGN_IDENTITY = "Apple Distribution";\n'
                    '    CODE_SIGN_STYLE = Automatic;\n'
                    "};\n"
                )
            },
            expect=Status.FAIL,
            expect_finding_contains="Apple Distribution",
        ),
        SelfTestCase(
            name="Sauberes Automatic Signing",
            files={
                "App.xcodeproj/project.pbxproj": (
                    "buildSettings = {\n"
                    '    CODE_SIGN_IDENTITY = "Apple Development";\n'
                    '    CODE_SIGN_STYLE = Automatic;\n'
                    "};\n"
                )
            },
            expect=Status.PASS,
        ),
    ],
)
def check_automatic_signing_distribution(ctx: Context) -> CheckResult:
    """Wenn CODE_SIGN_STYLE auf Automatic steht, bricht Xcode bei hartem CODE_SIGN_IDENTITY = 'Apple Distribution'
    mit 'conflicting provisioning settings' ab. Für automatisches Signing gehört 'Apple Development' (oder kein manueller Override) hinein."""
    title = "Automatisches Signing mit festem 'Apple Distribution'"
    pbx_files = ctx.files_named("project.pbxproj")
    if not pbx_files:
        return unmeasured("apple.automatic_signing_distribution_conflict", title,
                          "Keine project.pbxproj-Dateien gefunden.", PLATFORM)

    findings: list[Finding] = []
    measured = 0

    for pf in pbx_files:
        text = pf.text
        # Abschnitte suchen mit buildSettings
        blocks = re.findall(r"buildSettings\s*=\s*\{([^}]+)\};", text)
        for b_idx, block in enumerate(blocks):
            if "CODE_SIGN_STYLE" in block and "CODE_SIGN_IDENTITY" in block:
                measured += 1
                is_auto = bool(re.search(r'CODE_SIGN_STYLE\s*=\s*"?Automatic"?', block))
                is_dist = bool(re.search(r'CODE_SIGN_IDENTITY\s*=\s*"Apple Distribution"', block))
                if is_auto and is_dist:
                    # Zeilennummer im Original suchen
                    line_num = 1
                    for l_idx, l_raw in enumerate(pf.lines, start=1):
                        if 'CODE_SIGN_IDENTITY = "Apple Distribution"' in l_raw:
                            line_num = l_idx
                            break
                    findings.append(Finding(
                        check_id="apple.automatic_signing_distribution_conflict",
                        severity=Severity.ERROR,
                        message="CODE_SIGN_STYLE ist 'Automatic', aber CODE_SIGN_IDENTITY steht manuell auf 'Apple Distribution' — erzeugt Signatur-Konflikt in Xcode.",
                        file=pf.rel,
                        line=line_num,
                        evidence='CODE_SIGN_STYLE = Automatic; CODE_SIGN_IDENTITY = "Apple Distribution";',
                        fix="CODE_SIGN_IDENTITY auf 'Apple Development' setzen. Xcode wechselt bei automatischem Signing beim Archivieren selbstständig auf Distribution.",
                        guideline="IOS_DEBUGGING_GUIDELINES.md § Signing",
                    ))

    if measured == 0:
        return unmeasured("apple.automatic_signing_distribution_conflict", title,
                          "Keine Build-Konfigurationen mit Code-Signing-Einstellungen gefunden.", PLATFORM)
    return result_for("apple.automatic_signing_distribution_conflict", title, findings, measured,
                      "Build-Konfigurationen", PLATFORM)


@register(
    "apple.gitignore_xcode_user_data",
    "Xcode-Benutzerdaten (xcuserdata / *.xcuserstate) nicht in .gitignore ignoriert",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § Version Control",
    self_tests=[
        SelfTestCase(
            name="Xcode-Projekt ohne xcuserdata in gitignore",
            files={
                "App.xcodeproj/project.pbxproj": "// Xcode project\n",
                ".gitignore": "*.log\n.DS_Store\n",
            },
            expect=Status.FAIL,
            expect_finding_contains="xcuserdata",
        ),
        SelfTestCase(
            name="Xcode-Projekt mit xcuserdata in gitignore",
            files={
                "App.xcodeproj/project.pbxproj": "// Xcode project\n",
                ".gitignore": "*.log\nxcuserdata/\n*.xcuserstate\n",
            },
            expect=Status.PASS,
        ),
        SelfTestCase(name="defekt: Kommentare ignorieren keine Benutzerdaten", files={
            "App.xcodeproj/project.pbxproj": "// project\n",
            ".gitignore": "# xcuserdata/\n# *.xcuserstate\n"}, expect=Status.FAIL),
    ],
)
def check_gitignore_xcode_user_data(ctx: Context) -> CheckResult:
    """In jedem Apple-/Xcode-Projekt müssen xcuserdata und *.xcuserstate zwingend
    in .gitignore ignoriert werden, um Merge-Konflikte, lokale IDE-Zustände und
    Pfad-Leaks im Git-Repository zu verhindern."""
    title = "Xcode-Benutzerdaten nicht in .gitignore ignoriert"
    pbx_files = ctx.files_named("project.pbxproj")
    if not pbx_files:
        return unmeasured("apple.gitignore_xcode_user_data", title,
                          "Keine Xcode-Projekte im Arbeitsbereich gefunden.", PLATFORM)

    # Ask Git about effective ignore policy, including parent files and
    # negations. A shared workspace need not duplicate .gitignore per app.
    probes = []
    for sf in pbx_files:
        project_dir = os.path.dirname(sf.path)
        probes.extend([os.path.join(project_dir, "xcuserdata", "ruttla.xcuserdatad", "state"),
                       os.path.join(project_dir, "ruttla.xcuserstate")])
    try:
        repo = subprocess.run(["git", "-C", ctx.root, "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True, timeout=15)
        if repo.returncode == 0:
            ignored = subprocess.run(["git", "-C", ctx.root, "check-ignore", "--no-index", "-z", "--stdin"],
                                     input="\0".join(probes) + "\0", capture_output=True, text=True, timeout=15)
            if ignored.returncode not in (0, 1):
                return unmeasured("apple.gitignore_xcode_user_data", title, "Effektive Git-Ignore-Regeln konnten nicht gelesen werden.", PLATFORM)
            protected = set(ignored.stdout.split("\0"))
            findings = [Finding("apple.gitignore_xcode_user_data", Severity.ERROR,
                "Git ignoriert Xcode-Benutzerdaten an diesem Projekt nicht vollständig.",
                file=sf.rel, evidence="xcuserdata/ oder *.xcuserstate ist von Git nicht ignoriert",
                fix="Effektive .gitignore-Regeln ergänzen und widersprechende Negationen korrigieren.",
                guideline="IOS_DEBUGGING_GUIDELINES.md § Version Control")
                for i, sf in enumerate(pbx_files) if not all(p in protected for p in probes[i * 2:i * 2 + 2])]
            return result_for("apple.gitignore_xcode_user_data", title, findings, len(pbx_files), "Xcode-Projekte", PLATFORM)
    except (OSError, subprocess.SubprocessError):
        return unmeasured("apple.gitignore_xcode_user_data", title, "Git-Ignore-Prüfung ist nicht verfügbar.", PLATFORM)

    gitignore_files = ctx.files_named(".gitignore")
    gi_text = ""
    gi_path = ".gitignore"
    if gitignore_files:
        gi_text = gitignore_files[0].text
        gi_path = gitignore_files[0].rel
    else:
        full_gi = os.path.join(ctx.root, ".gitignore")
        if os.path.isfile(full_gi):
            try:
                with open(full_gi, "r", encoding="utf-8", errors="replace") as fh:
                    gi_text = fh.read()
            except Exception:
                pass

    findings: list[Finding] = []
    active = {line.strip() for line in gi_text.splitlines() if line.strip() and not line.lstrip().startswith("#")}
    if any(line.startswith("!") for line in active):
        return unmeasured("apple.gitignore_xcode_user_data", title, "Negierte Ignore-Regeln brauchen eine effektive Prüfung in einem Git-Repository.", PLATFORM)
    has_xcuserdata = bool(active & {"xcuserdata/", "**/xcuserdata/"})
    has_xcuserstate = bool(active & {"*.xcuserstate", "**/*.xcuserstate"})

    if not has_xcuserdata or not has_xcuserstate:
        missing = []
        if not has_xcuserdata:
            missing.append("xcuserdata/")
        if not has_xcuserstate:
            missing.append("*.xcuserstate")
        findings.append(Finding(
            check_id="apple.gitignore_xcode_user_data",
            severity=Severity.ERROR,
            message=f"In .gitignore fehlen Pflicht-Einträge für Xcode: {', '.join(missing)}.",
            file=gi_path,
            line=1,
            evidence=snippet(gi_text.splitlines()[0] if gi_text else "(keine oder leere .gitignore)"),
            fix="Füge 'xcuserdata/' und '*.xcuserstate' zu .gitignore hinzu.",
            guideline="IOS_DEBUGGING_GUIDELINES.md § Version Control",
        ))

    return result_for("apple.gitignore_xcode_user_data", title, findings,
                      len(pbx_files), "Xcode-Projekte", PLATFORM)


@register(
    "apple.project_generator_outdated",
    "Projektgenerator schreibt veralteten Xcode-Stand",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="IOS_DEBUGGING_GUIDELINES.md",
    self_tests=[
        SelfTestCase(
            name="negativ: Generator schreibt LastUpgradeCheck 1500",
            files={"scripts/gen.py": 'lines.append("\\t\\tLastUpgradeCheck = 1500;")\n'
                                     'scheme = \'LastUpgradeVersion = "1500"\'\n'},
            expect=Status.FAIL,
            expect_finding_contains="LastUpgradeCheck",
        ),
        SelfTestCase(
            name="gesund: Generator auf aktuellem Stand",
            files={"scripts/gen.py": f'lines.append("LastUpgradeCheck = {_MIN_LAST_UPGRADE_CHECK};")\n'
                                     f'scheme = \'LastUpgradeVersion = "{_MIN_LAST_UPGRADE_CHECK}"\'\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(name="gesund: Python aktualisiert alten Generatorstand", files={
            "tools/patch.py": 'content = content.replace("LastUpgradeCheck = 0500;", "LastUpgradeCheck = 2700;")\n'}, expect=Status.PASS),
        SelfTestCase(name="defekt: Python schreibt alten Stand als Ersatz", files={
            "tools/patch.py": 'content = content.replace("LastUpgradeCheck = 2700;", "LastUpgradeCheck = 0500;")\n'}, expect=Status.FAIL),
    ],
)
def check_project_generator(ctx: Context) -> CheckResult:
    """Wer die project.pbxproj generiert, kann 'Update to recommended settings'
    in Xcode nicht dauerhaft bestätigen: das nächste Generieren schreibt den
    alten Stand zurück. apple.project_settings sieht nur die Projektdatei; die
    Ursache steht im Generator (Beleg 2026-09-28: fest 1500, Meldung kam nach
    jedem Generieren wieder)."""
    title = "Projektgenerator schreibt veralteten Xcode-Stand"
    pattern = re.compile(r'(LastUpgradeCheck|LastUpgradeVersion)\s*=\s*\\?"?(\d{3,4})\b')
    candidates = [sf for sf in ctx.files(".py", ".rb", ".sh", ".js", ".mjs", ".ts",
                                         ".swift", ".yml", ".yaml")
                  if "LastUpgrade" in sf.text]
    if not candidates:
        return unmeasured("apple.project_generator_outdated", title,
                          "Kein Projektgenerator mit LastUpgradeCheck gefunden.", PLATFORM)
    findings: list[Finding] = []
    for sf in candidates:
        old_arguments = []
        if sf.ext == ".py":
            try:
                tree = ast.parse(sf.text)
                old_arguments = [node.args[0] for node in ast.walk(tree)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "replace" and len(node.args) >= 2
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)]
            except SyntaxError:
                pass
        for i, line in enumerate(sf.lines, 1):
            for m in pattern.finditer(line):
                byte_column = len(line[:m.start()].encode("utf-8"))
                if any(arg.lineno == i == arg.end_lineno and arg.col_offset <= byte_column < arg.end_col_offset for arg in old_arguments):
                    continue
                if int(m.group(2)) >= _MIN_LAST_UPGRADE_CHECK:
                    continue
                findings.append(Finding(
                    check_id="apple.project_generator_outdated",
                    severity=Severity.WARNING,
                    message=f"{m.group(1)} ist im Generator fest {m.group(2)} "
                            f"(aktuell {_MIN_LAST_UPGRADE_CHECK}) — Xcode fragt nach "
                            "jedem Generieren wieder nach 'Update to recommended settings'.",
                    file=sf.rel, line=i, evidence=snippet(line.strip()),
                    fix="In Xcode einmal aktualisieren, die geänderten Build-Settings "
                        "und LastUpgradeCheck/LastUpgradeVersion in den Generator "
                        "übernehmen, dann mit einer Drift-Prüfung absichern.",
                ))
    return result_for("apple.project_generator_outdated", title, findings,
                      len(candidates), "Projektgeneratoren", PLATFORM)


_SCENE_TITLE = "UIKit-App ohne Szenen-Lebenszyklus (startet mit dem iOS-27-SDK nicht)"
_IOS_APP_PLIST_KEY = re.compile(r"<key>(UILaunchStoryboardName|LSRequiresIPhoneOS)</key>")
_SWIFTUI_APP = re.compile(r"@main\s+struct\s+\w+\s*:\s*(?:\w+\s*,\s*)*App\b")


@register(
    "apple.uikit_app_without_scene_lifecycle",
    _SCENE_TITLE,
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § Szenen-Lebenszyklus",
    references=["https://developer.apple.com/documentation/technotes/tn3187-migrating-to-the-uikit-scene-based-life-cycle"],
    self_tests=[
        SelfTestCase(
            name="App-Plist ohne Szenen-Manifest (Capacitor-Vorlage bis 8.4)",
            files={
                "ios/App/App/Info.plist": (
                    "<plist><dict>\n<key>LSRequiresIPhoneOS</key>\n<true/>\n"
                    "<key>UILaunchStoryboardName</key>\n<string>LaunchScreen</string>\n"
                    "</dict></plist>\n"),
                "ios/App/App/AppDelegate.swift": (
                    "@UIApplicationMain\nclass AppDelegate: UIResponder, UIApplicationDelegate {\n"
                    "    var window: UIWindow?\n}\n"),
            },
            expect=Status.FAIL,
            expect_finding_contains="UIApplicationSceneManifest",
        ),
        SelfTestCase(
            name="App-Plist mit Szenen-Manifest (Capacitor ab 8.5)",
            files={
                "ios/App/App/Info.plist": (
                    "<plist><dict>\n<key>UILaunchStoryboardName</key>\n<string>LaunchScreen</string>\n"
                    "<key>UIApplicationSceneManifest</key>\n<dict/>\n</dict></plist>\n"),
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="SwiftUI-App: Szenen kommen aus @main App",
            files={
                "App/Info.plist": (
                    "<plist><dict>\n<key>LSRequiresIPhoneOS</key>\n<true/>\n</dict></plist>\n"),
                "App/MyApp.swift": "@main\nstruct MyApp: App {\n    var body: some Scene { WindowGroup { Text(\"x\") } }\n}\n",
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Manifest per Build-Setting erzeugt",
            files={
                "App/Info.plist": "<plist><dict>\n<key>LSRequiresIPhoneOS</key>\n<true/>\n</dict></plist>\n",
                "App.xcodeproj/project.pbxproj": "INFOPLIST_KEY_UIApplicationSceneManifest_Generation = YES;\n",
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Nur eine Datenschutz-Plist, keine App",
            files={"App/PrivacyInfo.xcprivacy.plist": "<plist><dict>\n</dict></plist>\n"},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_uikit_app_without_scene_lifecycle(ctx: Context) -> CheckResult:
    """Ab dem SDK nach iOS 26 startet eine UIKit-App ohne Szenen-Lebenszyklus
    nicht mehr (TN3187). Belegt am 07.10.2026: die iOS-Vorlage von Capacitor
    8.4.2 kannte nur das AppDelegate; erst 8.5 bringt SceneDelegate und
    Manifest mit. Gebaut wird trotzdem grün — der Fehler zeigt sich erst beim
    Start auf dem Gerät.

    Python statt TOML: geprüft wird ein FEHLEN (kein Manifest-Schlüssel), und
    die Ausnahmen liegen in anderen Dateien (SwiftUI-`App`, Build-Setting)."""
    plists = [sf for sf in ctx.all_files()
              if sf.rel.endswith(".plist") and _IOS_APP_PLIST_KEY.search(sf.text)]
    if not plists:
        return unmeasured("apple.uikit_app_without_scene_lifecycle", _SCENE_TITLE,
                          "Keine Info.plist einer iOS-App gefunden.", PLATFORM)

    swiftui = any(_SWIFTUI_APP.search(strip_comments(sf.text, sf.ext))
                  for sf in ctx.all_files() if sf.rel.endswith(".swift"))
    generated = any("INFOPLIST_KEY_UIApplicationSceneManifest_Generation = YES" in sf.text
                    for sf in ctx.all_files() if sf.rel.endswith("project.pbxproj"))

    findings: list[Finding] = []
    for pf in plists:
        if "<key>UIApplicationSceneManifest</key>" in pf.text or swiftui or generated:
            continue
        line = next((i + 1 for i, l in enumerate(pf.lines) if _IOS_APP_PLIST_KEY.search(l)), 1)
        findings.append(Finding(
            check_id="apple.uikit_app_without_scene_lifecycle",
            severity=Severity.ERROR,
            message="Info.plist einer iOS-App ohne UIApplicationSceneManifest — mit dem "
                    "iOS-27-SDK startet die App nicht.",
            file=pf.rel,
            line=line,
            evidence=snippet(pf.lines[line - 1]),
            fix="SceneDelegate anlegen und UIApplicationSceneManifest eintragen (TN3187). "
                "Bei Capacitor: auf ≥ 8.5 aktualisieren und die iOS-Vorlage neu erzeugen "
                "bzw. SceneDelegate.swift und das Manifest aus ihr übernehmen.",
            guideline="IOS_DEBUGGING_GUIDELINES.md § Szenen-Lebenszyklus",
        ))
    return result_for("apple.uikit_app_without_scene_lifecycle", _SCENE_TITLE, findings,
                      len(plists), "App-Info.plists", PLATFORM)
