"""Godot: Werte und Texte, die in Daten oder in den Katalog gehören.

Aus `rules.py` ausgelagert (Modulgröße).
"""

from __future__ import annotations

import re

from ruttla.core import (
    Context, CheckResult, Finding, Severity, Status, SelfTestCase,
    register, unmeasured, result_for, iter_matches, snippet, strip_comments,
)

from ._common import NOT_THE_GAME, PLATFORM, _gd



@register(
    "godot.balance_value_in_code",
    "Balancewert steht als Konstante im Code statt in Daten",
    platform=PLATFORM,
    severity=Severity.INFO,
    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § 3",
    self_tests=[
        SelfTestCase("gesund: Touch-Mindestfläche ist UI-Geometrie", {"src/a.gd": "extends RefCounted\nconst MIN_TOUCH_SIZE := 164.0\nconst MIN_TOUCH_WIDTH: float = 164.0\nconst MAX_TOUCH_HEIGHT = 240\n"}, Status.PASS),
        SelfTestCase("defekt: Touch-Schaden bleibt Balance", {"src/a.gd": "extends Node\nconst MIN_TOUCH_DAMAGE := 20\n"}, Status.FAIL),
        # Belegt 13./15.10.2026 (Brauhaus ResourceBar.MIN_WIDTH): ein Maß in einem
        # UI-Control ist Layout, kein Balancing.
        SelfTestCase("gesund: Mindestbreite eines UI-Controls", {"src/ui/bar.gd": "extends PanelContainer\nconst MIN_WIDTH: float = 360.0\nconst MAX_ROW_HEIGHT := 120\n"}, Status.PASS),
        SelfTestCase("defekt: Sprunghöhe außerhalb der UI bleibt Balance", {"src/a.gd": "extends CharacterBody3D\nconst MAX_JUMP_HEIGHT := 3.0\n"}, Status.FAIL),
        SelfTestCase("defekt: Lebenspunkte im UI-Control bleiben Balance", {"src/ui/hud.gd": "extends Control\nconst MAX_HEALTH := 100\n"}, Status.FAIL),
        SelfTestCase(
            name="Balancewert als const",
            files={"src/a.gd": "extends Node\nconst MAX_HEALTH := 100\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="aus Resource",
            files={"src/a.gd": "extends Node\n@export var stats: Resource\n"},
            expect=Status.PASS,
        ),
        SelfTestCase("gesund: Puffer, Filmlänge und Überlaufgrenze", {"src/a.gd": "extends Node\nconst MAX_BYTES := 1200\nconst DURATION := 6.7\nconst PRICE_LIMIT := 9000000\n"}, Status.PASS),
        SelfTestCase("gesund: Tempo einer Darstellung und Wert im Test", {"src/ui/helm_view.gd": "extends Node3D\nconst BUBBLE_SPEED := 5.0\n", "tests/a.gd": "extends Node\nconst MAX_HEALTH := 5\n"}, Status.PASS),
    ],
)
def check_balance_values(ctx: Context) -> CheckResult:
    title = "Balancewert steht als Konstante im Code statt in Daten"
    files = _gd(ctx)
    if not files:
        return unmeasured("godot.balance_value_in_code", title,
                          "Keine GDScript-Dateien gefunden.", PLATFORM)
    pat = re.compile(
        # Kampf- und Wirtschaftswerte. DURATION, RATE, AMOUNT, MIN_ und MAX_ allein fehlen mit
        # Absicht: Sie trafen Puffergrößen, Filmlängen und Prüfgrenzen (7 von 10 Stichproben,
        # 26.12.2026).
        r"^[ \t]*const\s+((?:\w+_)?(?:SPEED|DAMAGE|HEALTH|HP|COST|PRICE|REWARD|"
        r"COOLDOWN|CHANCE|JUMP_HEIGHT|OFFLINE_CAP|PER_SEC)(?:_\w+)?)\s*"
        # GDScript kennt 'const X = 1', 'const X := 1' und 'const X: int = 1'.
        r"(?::\s*\w*\s*)?=\s*[-\d.]+",
        # MULTILINE ist Pflicht: iter_matches sucht mit finditer über den GANZEN
        # Text, dort ankert '^' sonst nur am Dateianfang. Die Gegenprobe hat das
        # gefunden — der Regex war für sich richtig und traf trotzdem nie.
        re.IGNORECASE | re.MULTILINE,
    )
    # Die Ausnahme hängt an der Basisklasse der Datei (Zustand über die Datei),
    # deshalb bleibt der Check in Python statt als TOML-Muster.
    ui_base = re.compile(
        r"^extends[ \t]+(?:Control|Container|\w+Container|\w*Button|Label|RichTextLabel|"
        r"Panel|\w*Rect|\w+Bar|\w+Slider|LineEdit|TextEdit|ItemList|Tree|Range|SpinBox)\b",
        re.MULTILINE,
    )
    # Eine Obergrenze gegen Überlauf und ein Tempo in einer reinen Darstellung sind Technik.
    technical = re.compile(r"_LIMIT$", re.I)
    view_file = re.compile(r"(?i)(?:^|/)(?:presentation|views?|vfx|effects?)/|_(?:view|vfx|fx)\.gd$")
    has_data = any(
        sf.ext in (".tres", ".json", ".cfg") or "data" in sf.rel.lower()
        for sf in ctx.all_files()
    )
    findings: list[Finding] = []
    for sf in files:
        if NOT_THE_GAME.search(sf.rel):
            continue
        is_ui = ui_base.search(sf.text) is not None
        for line_no, m, raw in iter_matches(sf, pat):
            if re.fullmatch(r"(?:MIN|MAX)_TOUCH_(?:SIZE|WIDTH|HEIGHT)", m.group(1), re.I):
                continue  # UI units, not gameplay balancing; runtime size remains unmeasured.
            if technical.search(m.group(1)) or (
                    "SPEED" in m.group(1).upper() and (is_ui or view_file.search(sf.rel))):
                continue
            findings.append(Finding(
                check_id="godot.balance_value_in_code", severity=Severity.INFO,
                message=f"Balancewert '{m.group(1)}' als Konstante im Code.",
                file=sf.rel, line=line_no, evidence=snippet(raw),
                fix="In eine Resource (.tres) oder Datendatei legen — Balancing "
                    "ohne Neubau änderbar." + ("" if has_data else
                    " Im Projekt gibt es noch keine Datenablage dafür."),
                guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § 3",
            ))
    return result_for("godot.balance_value_in_code", title, findings, len(files),
                      "GDScript-Dateien", PLATFORM)


@register(
    "godot.hardcoded_ui_text",
    "Sichtbarer Text fest im GDScript statt über tr() oder Translation-Key",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz C (Katalogpflicht / i18n)",
    self_tests=[
        SelfTestCase(
            name="Hardcoded Text im Button",
            files={
                "src/ui.gd": 'extends Control\nfunc setup():\n\t$Button.text = "Spiel starten"\n',
            },
            expect=Status.FAIL,
            expect_finding_contains="Spiel starten",
        ),
        SelfTestCase(
            name="Uebersetzt via tr()",
            files={
                "src/ui.gd": 'extends Control\nfunc setup():\n\t$Button.text = tr("BTN_START")\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Reiner Translation-Key in Grossbuchstaben",
            files={
                "src/ui.gd": 'extends Control\nfunc setup():\n\t$Button.text = "BTN_START"\n',
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Schlüssel mit Punkten, Symbole und Testdatei",
            files={
                "src/ui.gd": 'extends Control\nfunc setup():\n\tvsync.text = "ui.vsync"\n\tpfeil.text = "▲\\n│"\n',
                "tests/unit/test_ui.gd": 'extends Node\nfunc run():\n\tfeld.text = "crate"\n',
            },
            expect=Status.PASS,
        ),
    ],
)
def check_hardcoded_ui_text(ctx: Context) -> CheckResult:
    """Findet sichtbare UI-Texte, die als wörtliche Zeichenketten in .text oder
    .placeholder_text zugewiesen werden, statt tr() oder Translation-Keys zu nutzen."""
    title = "Sichtbarer Text fest im GDScript statt über tr() oder Translation-Key"
    files = _gd(ctx)
    if not files:
        return unmeasured("godot.hardcoded_ui_text", title,
                          "Keine GDScript-Dateien gefunden.", PLATFORM)

    # Zuweisungen an UI-Text-Eigenschaften sowie Aufrufe von UI-Factory-Methoden mit Rohstrings
    ui_assign = re.compile(
        r'\b(?:(?:\w+|\$|\$"\w+")\.)?(text|placeholder_text|tooltip_text)\s*=\s*(.+)'
    )
    ui_factory_call = re.compile(
        r'\bUIF\.(?:title|subtitle|button)\(\s*(.+?)(?:,.*|\))\s*$'
    )
    # Reiner String-Literal: beginnt und endet mit Anführungszeichen
    literal_str = re.compile(r'^"([^"\n]{2,})"$')
    # Reiner Key: mindestens 3 Zeichen, nur Großbuchstaben, Ziffern und Unterstriche
    is_translation_key = re.compile(r'^[A-Z0-9_]{3,}$')

    findings: list[Finding] = []
    measured = 0

    for sf in files:
        if NOT_THE_GAME.search(sf.rel):
            continue
        body = strip_comments(sf.text, sf.ext)
        lines = body.splitlines()
        for idx, line in enumerate(lines, start=1):
            m = ui_assign.search(line)
            prop_name = ""
            rhs = ""
            if m:
                prop_name = f".{m.group(1)}"
                rhs = m.group(2).strip()
            else:
                m_call = ui_factory_call.search(line)
                if m_call:
                    prop_name = "UIF-Aufruf"
                    rhs = m_call.group(1).strip()

            if not prop_name:
                continue
            measured += 1

            str_match = literal_str.match(rhs)
            if not str_match:
                # Kein reines Literal (z. B. tr(...), Variable, Funktionsaufruf) -> sauber
                continue

            raw_text = str_match.group(1).strip()

            # Translation-Key in Großbuchstaben (z. B. "BTN_START") ist in Godot legitim
            if is_translation_key.match(raw_text):
                continue
            # Auch „ui.vsync" ist ein Schlüssel: Godot übersetzt .text selbst (auto_translate_mode).
            # Und ohne einen Buchstaben gibt es nichts zu übersetzen („▲", „◆ ◆ ◇").
            if re.fullmatch(r"[a-z0-9_]+(?:\.[a-z0-9_]+)+", raw_text) or not re.search(
                    r"[^\W\d_]", raw_text.replace("\\n", "")):
                continue

            # Reine Format-Strings oder Zahlen ignorieren
            if raw_text.startswith("%") or raw_text.isdigit():
                continue

            orig = sf.lines[idx - 1] if idx <= len(sf.lines) else line
            findings.append(Finding(
                check_id="godot.hardcoded_ui_text",
                severity=Severity.WARNING,
                message=f"Hardcoded Anzeigetext in {prop_name}: \"{snippet(raw_text, 40)}\"",
                file=sf.rel,
                line=idx,
                evidence=snippet(orig),
                fix="Über tr(\"...\") lokalisieren oder als Translation-Key hinterlegen.",
                guideline="CLAUDE.md § Grundsatz C (Katalogpflicht / i18n)",
            ))

    if measured == 0:
        return unmeasured("godot.hardcoded_ui_text", title,
                          "Keine Zuweisungen an UI-Text-Eigenschaften gefunden.", PLATFORM)
    return result_for("godot.hardcoded_ui_text", title, findings, measured,
                      "UI-Text-Zuweisungen", PLATFORM)
