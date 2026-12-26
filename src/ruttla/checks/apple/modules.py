"""Apple: which module or bundle symbol exists in which build target.

Split from project.py; shared helpers in _common.py.
"""

from __future__ import annotations

import os
import re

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

from ._common import _pbx_text, PLATFORM


@register(
    "apple.bundle_module_outside_spm_resources",
    "Bundle.module ohne SPM-Target mit Ressourcen",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § Buildort & Toolchain",
    self_tests=[
        SelfTestCase(
            name="Bundle.module ohne Package.swift",
            files={"Sources/App/V.swift":
                   "import SwiftUI\nlet b = Bundle.module\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Package-Target mit resources",
            files={
                "Package.swift": (
                    "// swift-tools-version:5.9\n"
                    "import PackageDescription\n"
                    "let package = Package(name: \"App\", targets: [\n"
                    "  .target(name: \"App\", resources: [.process(\"Assets\")])\n"
                    "])\n"
                ),
                "Sources/App/V.swift": "import SwiftUI\nlet b = Bundle.module\n",
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Test-Target mit resources liegt unter Tests/",
            files={
                "Package.swift": (
                    "// swift-tools-version:5.9\n"
                    "import PackageDescription\n"
                    "let package = Package(name: \"App\", targets: [\n"
                    "  .testTarget(name: \"AppTests\", resources: [.copy(\"Fixtures\")])\n"
                    "])\n"
                ),
                "Tests/AppTests/T.swift": "import XCTest\nlet b = Bundle.module\n",
            },
            expect=Status.PASS,
        ),
    ],
)
def check_bundle_module(ctx: Context) -> CheckResult:
    """'Type Bundle has no member module' — der Fehler schlägt erst beim Bauen
    auf macOS zu, ist aber statisch erkennbar.

    `Bundle.module` ist KEIN Standard-API von Foundation. SwiftPM generiert das
    Symbol pro Target, und nur dann, wenn dieses Target Ressourcen deklariert
    (`resources:` oder ein erkanntes Ressourcenverzeichnis). Fehlt das, oder
    liegt die Datei in einem reinen Xcode-Target, existiert `Bundle.module` nicht.

    Gemessen wird die EIGENSCHAFT "die Datei gehört zu einem SPM-Target mit
    Ressourcen", nicht die Bauform — ein Projekt darf beides mischen.
    Der Ersatz im Xcode-Fall ist `Bundle.main` oder ein `Bundle(for:)` über
    eine Klasse des eigenen Moduls.
    """
    title = "Bundle.module ohne SPM-Target mit Ressourcen"
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.bundle_module_outside_spm_resources", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)

    pat = re.compile(r"\bBundle\s*\.\s*module\b")
    users = [sf for sf in swift
             if sf.ext == ".swift"
             and os.path.basename(sf.rel) != "Package.swift"
             and pat.search(strip_comments(sf.text, sf.ext))]
    if not users:
        return unmeasured("apple.bundle_module_outside_spm_resources", title,
                          "Kein Bundle.module im Projekt — nichts zu messen.",
                          PLATFORM)

    manifests = [sf for sf in ctx.all_files()
                 if os.path.basename(sf.rel) == "Package.swift"]
    if not manifests:
        findings = [Finding(
            check_id="apple.bundle_module_outside_spm_resources",
            severity=Severity.ERROR,
            message="Bundle.module benutzt, aber es gibt kein Package.swift — "
                    "das Symbol wird nur von SwiftPM erzeugt.",
            file=sf.rel,
            line=next((i for i, ln in enumerate(sf.lines, 1) if pat.search(ln)), None),
            evidence=snippet(next((ln for ln in sf.lines if pat.search(ln)), "")),
            fix="Auf 'Bundle.main' umstellen, oder — wenn ein eigenes Bundle "
                "gemeint ist — 'Bundle(for: EineKlasseDesModuls.self)'.",
            guideline="IOS_DEBUGGING_GUIDELINES.md",
        ) for sf in users]
        return failed("apple.bundle_module_outside_spm_resources", title,
                      findings, len(users), "Dateien mit Bundle.module", PLATFORM)

    # Targets mit Ressourcen aus dem Manifest lesen. Der Name des Targets
    # bestimmt das Quellverzeichnis (Sources/<Name>), sofern kein 'path:' steht.
    resource_targets: dict[str, str] = {}
    for mf in manifests:
        text = strip_comments(mf.text, ".swift")
        for m in re.finditer(r"\.(target|executableTarget|testTarget)\s*\(", text):
            depth, i = 1, m.end()
            while i < len(text) and depth:
                if text[i] == "(":
                    depth += 1
                elif text[i] == ")":
                    depth -= 1
                i += 1
            block = text[m.end(): i]
            nm = re.search(r'name\s*:\s*"([^"]+)"', block)
            if not nm:
                continue
            if not re.search(r"\bresources\s*:", block):
                continue
            pm = re.search(r'path\s*:\s*"([^"]+)"', block)
            base = os.path.dirname(mf.rel)
            default = "Tests" if m.group(1) == "testTarget" else "Sources"
            sub = pm.group(1) if pm else os.path.join(default, nm.group(1))
            resource_targets[nm.group(1)] = os.path.normpath(
                os.path.join(base, sub)) if base else os.path.normpath(sub)

    if not resource_targets:
        reason_fix = ("Im Package.swift dem betreffenden Target 'resources: "
                      "[.process(\"…\")]' geben — ohne Ressourcen erzeugt SwiftPM "
                      "kein Bundle.module. Oder auf 'Bundle.main' umstellen.")
    else:
        reason_fix = ("Die Datei liegt außerhalb der Targets mit Ressourcen "
                      f"({', '.join(sorted(resource_targets))}). Entweder ins "
                      "Target verschieben, dem Target Ressourcen geben, oder "
                      "'Bundle.main' verwenden.")

    findings: list[Finding] = []
    for sf in users:
        rel_norm = os.path.normpath(sf.rel)
        inside = any(
            rel_norm == d or rel_norm.startswith(d + os.sep)
            for d in resource_targets.values()
        )
        if inside:
            continue
        line = next((i for i, ln in enumerate(sf.lines, 1) if pat.search(ln)), None)
        findings.append(Finding(
            check_id="apple.bundle_module_outside_spm_resources",
            severity=Severity.ERROR,
            message="Bundle.module in einer Datei, die zu keinem SPM-Target mit "
                    "Ressourcen gehört — 'Type Bundle has no member module'.",
            file=sf.rel, line=line,
            evidence=snippet(next((ln for ln in sf.lines if pat.search(ln)), "")),
            fix=reason_fix,
            guideline="IOS_DEBUGGING_GUIDELINES.md",
        ))
    return result_for("apple.bundle_module_outside_spm_resources", title,
                      findings, len(users), "Dateien mit Bundle.module", PLATFORM)


@register(
    "apple.unguarded_module_import",
    "Ungeschützter Modul-Import in einem Single-Target-Projekt",
    platform=PLATFORM,
    severity=Severity.ERROR,
    guideline="swiftui_multiplatform_guideline.md § 6",
    self_tests=[
        SelfTestCase(
            name="Core-Import ungeschuetzt",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\n",
                   "App/V.swift": "import SwiftUI\nimport AppCore\nstruct V: View { var body: some View { Text(\"x\") } }\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Core-Import geschuetzt",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\n",
                   "App/V.swift": "import SwiftUI\n#if canImport(AppCore)\nimport AppCore\n#endif\nstruct V: View { var body: some View { Text(\"x\") } }\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Apple Grafikframeworks sind Systemmodule",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\n",
                   "App/Renderer.swift": "import QuartzCore\nimport MetalKit\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="VisionKit ist ein Systemmodul",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\n",
                   "Scan/Plugin.swift": "import UIKit\nimport VisionKit\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Unbekanntes Modul neben Grafikframeworks",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\n",
                   "App/Renderer.swift": "import QuartzCore\nimport MetalKit\nimport AppCore\n"},
            expect=Status.FAIL,
            expect_finding_contains="AppCore",
        ),
        SelfTestCase(
            name="Modul aus einem verknüpften lokalen Paket",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\nisa = XCSwiftPackageProductDependency; productName = AppCore;\n",
                   "App/V.swift": "import AppCore\nimport WebKit\nimport CryptoKit\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Modul ist ein Target im Package.swift",
            files={"P.xcodeproj/project.pbxproj": "isa = PBXNativeTarget;\n",
                   "Package.swift": 'import PackageDescription\nlet package = Package(name: "P", targets: [.target(name: "AppCore")])\n',
                   "Sources/CLI/main.swift": "import AppCore\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_module_import(ctx: Context) -> CheckResult:
    """Prüft nur, wenn das Projekt tatsächlich Single-Target ist — sonst ist ein
    Core-Import völlig richtig und das Gate falsch-positiv."""
    title = "Ungeschützter Modul-Import in einem Single-Target-Projekt"
    pbx = _pbx_text(ctx)
    if not pbx:
        return unmeasured("apple.unguarded_module_import", title,
                          "Kein .xcodeproj gefunden.", PLATFORM)
    content, _ = pbx
    targets = re.findall(r"isa\s*=\s*PBXNativeTarget", content)
    if len(targets) > 1:
        return unmeasured(
            "apple.unguarded_module_import", title,
            f"Projekt hat {len(targets)} Targets — ein Modul-Import ist dort "
            "regulär. Die Regel gilt nur für Single-Target-Projekte.",
            PLATFORM,
        )
    swift = ctx.files(".swift")
    if not swift:
        return unmeasured("apple.unguarded_module_import", title,
                          "Keine Swift-Dateien gefunden.", PLATFORM)
    pat = re.compile(r"^\s*import\s+([A-Za-z0-9_]+(?:Core|Kit|Shared))\s*$")
    system_modules = {
        "SwiftUI", "UIKit", "AppKit", "Foundation", "CoreData", "CoreGraphics",
        "CoreLocation", "CoreImage", "CoreML", "CoreMotion", "CoreText",
        "CoreBluetooth", "CoreAudio", "CoreMedia", "CoreVideo", "CoreHaptics",
        "CoreSpotlight", "CoreTelephony", "CoreNFC", "WidgetKit", "StoreKit",
        "MapKit", "PhotosUI", "PDFKit", "SpriteKit", "SceneKit", "ARKit",
        "HealthKit", "HomeKit", "CloudKit", "PassKit", "MessageUI", "EventKit",
        "AVKit", "GameKit", "WatchKit", "CarPlay", "TipKit", "Charts",
        # Apple SDK modules, not missing app-owned targets:
        # https://developer.apple.com/documentation/quartzcore
        # https://developer.apple.com/documentation/metalkit
        "QuartzCore", "MetalKit",
        # Kamera-Scanner (DataScannerViewController), belegt an Merkma
        # native/barcode-scanner am 08.10.2026:
        # https://developer.apple.com/documentation/visionkit
        "VisionKit",
        # https://developer.apple.com/documentation/technologies — jedes Systemmodul mit der
        # gesuchten Endung. Eine Lücke hier ist ein Fehlalarm (Stichprobe vom 26.12.2026:
        # WebKit und CryptoKit).
        "AccessorySetupKit", "ActivityKit", "AlarmKit", "BrowserEngineKit", "CallKit",
        "ClassKit", "ClockKit", "CoreAudioKit", "CryptoKit", "CryptoTokenKit", "DriverKit",
        "EnergyKit", "FinanceKit", "GameplayKit", "IOKit", "InputMethodKit", "JavaScriptCore",
        "LiveCommunicationKit", "MarketplaceKit", "MetricKit", "MusicKit", "OSAKit",
        "PencilKit", "PermissionKit", "PushKit", "RealityKit", "SafetyKit", "ScreenCaptureKit",
        "SensorKit", "ShazamKit", "SwiftUICore", "TVMLKit", "TVUIKit", "WeatherKit", "WebKit",
    }
    # Eigene Module sind regulär, wenn ein Paket sie liefert: als Produkt im Xcode-Projekt
    # verknüpft oder als Target im Package.swift desselben Repositories.
    own_modules = set(re.findall(r'productName\s*=\s*"?(\w+)"?\s*;', content))
    for sf in swift:
        if os.path.basename(sf.rel) == "Package.swift":
            own_modules |= set(re.findall(
                r'\.(?:target|executableTarget|library)\s*\(\s*name\s*:\s*"(\w+)"',
                strip_comments(sf.text, sf.ext)))
    findings: list[Finding] = []
    for sf in swift:
        for idx, raw in enumerate(sf.lines, start=1):
            m = pat.match(raw)
            if not m or m.group(1) in system_modules | own_modules:
                continue
            window = "\n".join(sf.lines[max(0, idx - 4): idx])
            if f"canImport({m.group(1)})" in window:
                continue
            findings.append(Finding(
                check_id="apple.unguarded_module_import", severity=Severity.ERROR,
                message=f"'{m.group(1)}' ungeschützt importiert.",
                file=sf.rel, line=idx, evidence=snippet(raw),
                fix=f"In '#if canImport({m.group(1)})' einschließen — in einem "
                    "Single-Target-Projekt existiert das Modul nicht.",
                guideline="swiftui_multiplatform_guideline.md § 6",
            ))
    return result_for("apple.unguarded_module_import", title, findings,
                      len(swift), "Swift-Dateien", PLATFORM)
