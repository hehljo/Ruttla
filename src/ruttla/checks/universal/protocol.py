"""Universal: published formats evolve safely.

Split from the original checks/universal.py; background and
shared helpers in _common.py.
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

from ._common import NON_PRODUCT_PATH


def _attributes_above(body: str, start: int) -> str:
    """Die Attribut- und Annotationszeilen direkt über einer Deklaration."""
    kept: list[str] = []
    for line in reversed(body[:start].splitlines()):
        text = line.strip()
        if not text or text[-1] in "{};":
            break
        kept.append(text)
    return "\n".join(kept)


@register(
    "protocol.version_bump_without_fallback",
    "Enum eines veröffentlichten Formats ohne Unknown-Fallback",
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz E",
    self_tests=[
        SelfTestCase(
            name="Enum ohne Fallback",
            files={"src/api/types.ts": 'import { z } from "zod";\nexport enum Kind { Text, Image }\nexport const S = z.enum(["a"]);\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Enum mit Unknown",
            files={"src/api/types.ts": 'import { z } from "zod";\nexport enum Kind { Text, Image, Unknown }\nexport const S = z.enum(["a"]);\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Swift lokale Enums neben fremdem Decoder",
            files={"App/Screen.swift": 'enum Selection: String { case session, persistent }\n'
                   'enum SelectionKind { case movies, shows }\n'
                   'enum SelectionStore { static let decoder = JSONDecoder() }\n'
                   'struct Payload: Codable { let name: String }\n'},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="Swift CodingKeys sind keine offenen Protokollwerte",
            files={"App/Models.swift": 'struct Payload: Codable {\n'
                   '  let title: String\n'
                   '  enum CodingKeys: String, CodingKey { case title }\n}\n'},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="Swift expliziter Decoder mit Fallback",
            files={"App/Models.swift": 'import Foundation\n'
                   'enum Kind: String, Decodable {\n'
                   '  case text, unknown\n'
                   '  init(from decoder: Decoder) throws {\n'
                   '    let value = try decoder.singleValueContainer().decode(String.self)\n'
                   '    self = Kind(rawValue: value) ?? .unknown\n  }\n}\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Swift serialisierter Wert ohne Fallback",
            files={"App/Models.swift": 'private enum Kind: String, Codable { case text, image }\n'},
            expect=Status.FAIL,
            expect_finding_contains="Kind",
        ),
        SelfTestCase(
            name="Swift Konformitaet in Extension",
            files={"App/Models.swift": 'enum Kind: String { case text, image }\n'
                   'extension Kind: Swift.Decodable {}\n'},
            expect=Status.FAIL,
            expect_finding_contains="Kind",
        ),
        SelfTestCase(
            name="Swift Kommentar ist keine Konformitaet",
            files={"App/Models.swift": '// enum Kind: Codable\n'
                   'enum Kind: String { case text, image }\n'
                   '// extension Kind: Decodable {}\n'},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="Rust: Programmzustand neben serde ist kein Protokollwert",
            files={"src/main.rs": "use serde::Deserialize;\n#[derive(Deserialize)]\nstruct Config { a: u8 }\n\n"
                                  "#[derive(Clone, Copy)]\nenum Preview { Ready, Busy }\n"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="Rust: gelesenes Enum ohne Fallback",
            files={"src/main.rs": "use serde::Deserialize;\n#[derive(Debug, Deserialize)]\n#[serde(rename_all = \"snake_case\")]\n"
                                  "pub enum Event { Join, Leave }\n"},
            expect=Status.FAIL,
        ),
    ],
)
def check_protocol_enum(ctx: Context) -> CheckResult:
    """Ein alter Client muss einen neuen Enum-Wert ignorieren können, statt
    daran zu sterben. Gemessen wird an Enums, die von Serialisierung erreicht
    werden — nicht an jedem Enum im Projekt. Swift benötigt eine explizite
    Codable-/Decodable-Konformität am Enum oder in einer gleichnamigen
    Extension derselben Datei. Ein fremder JSONDecoder oder Codable-Struct
    ist kein Beleg; CodingKey-Enums sind keine offenen Protokollwerte.
    Cross-file Extensions und die tatsächliche Ausführung eines Decoders
    werden nicht bewiesen. Ein benannter Unknown-Fall allein garantiert
    keine tolerante Decodierung; dafür ist ein Laufzeittest erforderlich."""
    title = "Enum eines veröffentlichten Formats ohne Unknown-Fallback"
    serde_hint = re.compile(
        r"(?i)(Codable|Decodable|@Serializable|serde|JsonConverter|"
        r"JSONDecoder|json\.loads|JSON\.parse|z\.enum|Protobuf|from_json|to_json)"
    )
    enum_decl = re.compile(
        r"^[ \t]*((?:(?:public|export|internal|private|fileprivate|package|pub(?:\([^)]*\))?)\s+)*)enum\s+(?:class\s+)?(\w+)",
        re.MULTILINE,
    )
    fallback = re.compile(r"(?i)\b(unknown|unrecognized|other|default|fallback|future)\b")
    findings: list[Finding] = []
    units = 0
    for sf in ctx.files(".swift", ".ts", ".kt", ".cs", ".rs"):
        body = strip_comments(sf.text, sf.ext)
        if not serde_hint.search(body):
            continue
        for m in enum_decl.finditer(body):
            if sf.ext == ".swift":
                brace = body.find("{", m.end())
                if brace < 0:
                    continue
                header = body[m.end():brace]
                if re.search(r"\bCodingKey\b", header):
                    continue
                conforms = r":[^{}]*\b(?:Codable|Decodable)\b"
                extension = re.compile(
                    r"\bextension\s+" + re.escape(m.group(2)) + conforms)
                if not re.search(conforms, header) and not extension.search(body):
                    continue
            # Rust und Kotlin schreiben die Serialisierung an das Enum selbst. Ohne sie ist es
            # ein Programmzustand (4 von 10 Stichproben, 26.12.2026).
            if sf.ext in (".rs", ".kt") and not re.search(
                    r"\bDeserialize\b|@Serializable\b", _attributes_above(body, m.start())):
                continue
            units += 1
            start = m.end()
            depth = 0
            end = start
            for i in range(start, min(len(body), start + 4000)):
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                    if depth == 0:
                        end = i
                        break
            block = body[start:end]
            if fallback.search(block):
                continue
            line_no = body.count("\n", 0, m.start()) + 1
            findings.append(Finding(
                check_id="protocol.version_bump_without_fallback",
                severity=Severity.WARNING,
                message=f"Enum '{m.group(2)}' wird serialisiert, hat aber keinen "
                        "Unknown-Fallback.",
                file=sf.rel, line=line_no, evidence=snippet(m.group(0)),
                fix="Fallback an der Decodiergrenze implementieren und einen "
                    "unbekannten Eingabewert testen. In Swift reicht ein "
                    "Unknown-Case allein bei synthetisiertem Decodable nicht.",
                guideline="CLAUDE.md § Grundsatz E",
            ))
    if units == 0:
        return unmeasured("protocol.version_bump_without_fallback", title,
                          "Keine serialisierten Enums gefunden.")
    return result_for("protocol.version_bump_without_fallback", title, findings,
                      units, "Enums")


@register(
    "protocol.ui_named_runtime_term",
    "Geteilter Laufzeitbegriff ist nach der Oberfläche benannt",
    severity=Severity.WARNING,
    guideline="CLAUDE.md § Grundsatz E — Namensregel",
    self_tests=[
        SelfTestCase(
            name="Feld nach Oberflaeche benannt",
            files={"src/api/dto.ts": 'export interface Msg {\n  sidebarState: string;\n}\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Feld nach der Sache benannt",
            files={"src/api/dto.ts": 'export interface Msg {\n  workspaceState: string;\n}\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Sachbegriff und zufällige Buchstabenfolge",
            files={"src/api/dto.ts": 'export interface Msg {\n  mixpanelToken: string;\n  rowid: number;\n  cardNumber: string;\n}\n'},
            expect=Status.PASS,
        ),
    ],
)
def check_ui_naming(ctx: Context) -> CheckResult:
    """Ein zweiter Client hat diese Oberfläche nicht — der Name lügt ab dem Tag,
    an dem er existiert."""
    title = "Geteilter Laufzeitbegriff ist nach der Oberfläche benannt"
    # `row`, `card` und `tile` fehlen mit Absicht: Tabellenzeile, Chipkarte und Kartenkachel sind
    # Sachbegriffe, `panel` ist auch ein Comicbild. Gesucht wird das ganze Wort, nicht die
    # Buchstabenfolge (alle 10 Stichproben vom 26.12.2026 waren solche Treffer).
    ui_words = r"(?:sidebar|widget|tooltip|popup|modal|badge|drawer)s?"
    # Gemessen wird am Protokoll-/API-Bereich, nicht an Komponenten.
    api_hint = re.compile(r"(?i)(api|rpc|proto|schema|dto|payload|message|event|command|server)")
    field_decl = re.compile(
        r"^[ \t]*(?:(?:public|readonly|let|var|val|pub)\s+)*(\"?\w+\"?)\s*\??:\s*(?!(?:None|Some|true|false)\b)[\w\"'\[]", re.MULTILINE
    )
    word = re.compile(ui_words, re.IGNORECASE)
    findings: list[Finding] = []
    units = 0
    for sf in ctx.files(".ts", ".swift", ".kt", ".cs", ".proto", ".rs", ".py"):
        if not api_hint.search(sf.rel) or NON_PRODUCT_PATH.search(sf.rel):
            continue
        units += 1
        body = strip_comments(sf.text, sf.ext)
        for m in field_decl.finditer(body):
            parts = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", m.group(1))
            if not any(word.fullmatch(part) for part in parts):
                continue
            line_no = body.count("\n", 0, m.start()) + 1
            raw = sf.lines[line_no - 1] if line_no <= len(sf.lines) else ""
            findings.append(Finding(
                check_id="protocol.ui_named_runtime_term",
                severity=Severity.WARNING,
                message=f"Feld '{m.group(1).strip()}' in einer Schnittstellendatei "
                        "ist nach einer Oberfläche benannt.",
                file=sf.rel, line=line_no, evidence=snippet(raw),
                fix="Nach der Sache benennen, nicht nach der Anzeige, die sie "
                    "gerade darstellt.",
                guideline="CLAUDE.md § Grundsatz E",
            ))
    if units == 0:
        return unmeasured("protocol.ui_named_runtime_term", title,
                          "Keine Schnittstellendateien (api/proto/dto/...) gefunden.")
    return result_for("protocol.ui_named_runtime_term", title, findings, units)
