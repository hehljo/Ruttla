"""Animated GLB models drawn as many separate meshes instead of one skinned mesh."""

from __future__ import annotations

import json
import os
import struct

from ruttla.core import (
    CheckResult, Context, Finding, SelfTestCase, Severity, Status,
    register, result_for, unmeasured,
)

_ID = "assets.glb_animated_unskinned_parts"
_TITLE = "GLB: animiertes Modell aus vielen Einzelnetzen ohne Skin"
_GUIDE = "GUIDELINES.md § Animated GLB models"
_LIMIT = 64
# glTF 2.0, Abschnitt „Binary glTF Layout“: Kennung "glTF" und Chunktyp "JSON".
_GLB_MAGIC = 0x46546C67
_JSON_CHUNK = 0x4E4F534A
_ASCII_MAX = 127
# Die Länge des JSON-Chunks steht in der Datei selbst. Ohne Grenze belegt ein Kopf von 20 Bytes bis zu 4 GiB.
_MAX_JSON_BYTES = 16 * 1024 * 1024


def _pad(data: str) -> str:
    """Pad with spaces until every byte of both length fields is ASCII (self-tests are text files)."""
    while len(data) % 4 or max(struct.pack("<II", len(data), len(data) + 20)) > _ASCII_MAX:
        data += " "
    return data


def _gltf(parts: int, *, skin: bool = False, animated: bool = True) -> dict[str, str]:
    nodes = [{"mesh": 0, **({"skin": 0} if skin else {})} for _ in range(parts)]
    channels = [{"sampler": 0, "target": {"node": i, "path": "rotation"}} for i in range(parts)]
    doc = {"asset": {"version": "2.0"}, "nodes": nodes, "animations": [{"channels": channels}] if animated else []}
    return {"assets/figure.gltf": json.dumps(doc, separators=(",", ":"))}


def _glb(parts: int, *, claimed: int = 0, **options: bool) -> dict[str, str]:
    body = _pad(_gltf(parts, **options)["assets/figure.gltf"])
    head = struct.pack("<IIIII", _GLB_MAGIC, 2, len(body) + 20, claimed or len(body), _JSON_CHUNK)
    return {"assets/figure.glb": head.decode("ascii") + body}


@register(
    _ID, _TITLE, severity=Severity.WARNING, guideline=_GUIDE,
    references=("https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins",),
    rationale=(
        "Reproduced: a generated paper figure wrote every rigid sheet as its own "
        "mesh node. 303 animated mesh nodes meant 668 draw calls for one figure. "
        "One skinned mesh with one joint per vertex and one primitive per color "
        "drew the same triangles in 9 calls. Only nodes that carry a mesh, have "
        "no skin and are the target of an animation channel count. Static scenes "
        "with many meshes are not reported. A parent moving many static child "
        "meshes is not covered by this bounded check."
    ),
    self_tests=[
        SelfTestCase("defekt: viele animierte Einzelnetze", _gltf(_LIMIT + 1), Status.FAIL,
                     expect_finding_contains="65 animierte"),
        SelfTestCase("gesund: Skin (glTF)", _gltf(_LIMIT + 1, skin=True), Status.PASS),
        SelfTestCase("defekt: binäres GLB", _glb(_LIMIT + 1), Status.FAIL, expect_finding_contains="65 animierte"),
        SelfTestCase("gesund: Grenze", _glb(_LIMIT), Status.PASS),
        SelfTestCase("gesund: Skin", _glb(_LIMIT + 1, skin=True), Status.PASS),
        SelfTestCase("gesund: unbewegte Szene", _glb(_LIMIT + 1, animated=False), Status.PASS),
        SelfTestCase("kein GLB", {"assets/readme.txt": "leer"}, Status.UNMEASURED),
        SelfTestCase("abgeschnittenes GLB", {"assets/figure.glb": "glTF"}, Status.UNMEASURED),
        SelfTestCase("JSON-Länge über der Grenze", _glb(_LIMIT + 1, claimed=0x01010101), Status.UNMEASURED),
    ],
)
def check_glb_animated_unskinned_parts(ctx: Context) -> CheckResult:
    """Parsing a binary container is no line pattern, therefore a Python check."""
    findings: list[Finding] = []
    unreadable: list[str] = []
    units = 0
    # Large models exceed gate.max_file_bytes; only their JSON header is read here.
    models = [source.rel for source in ctx.files(".glb", ".gltf")]
    models += [skip.rel for skip in ctx.coverage().skipped if skip.rel.lower().endswith(".glb")]
    for rel in models:
        try:
            with open(os.path.join(ctx.root, rel), "rb") as handle:
                if rel.lower().endswith(".gltf"):
                    doc = json.load(handle)
                else:
                    magic, _, _, length, kind = struct.unpack("<IIIII", handle.read(20))
                    if magic != _GLB_MAGIC or kind != _JSON_CHUNK:
                        raise ValueError("kein glTF-Container")
                    if length > _MAX_JSON_BYTES:
                        raise ValueError("JSON-Chunk zu groß")
                    doc = json.loads(handle.read(length))
            nodes = doc.get("nodes", [])
            targets = {
                channel["target"].get("node")
                for animation in doc.get("animations", []) for channel in animation["channels"]
            }
            count = sum(1 for i, node in enumerate(nodes) if i in targets and "mesh" in node and "skin" not in node)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, struct.error, RecursionError):
            unreadable.append(rel)
            continue
        units += 1
        if count > _LIMIT:
            findings.append(Finding(
                check_id=_ID, severity=Severity.WARNING, file=rel,
                message=f"{count} animierte Einzelnetze ohne Skin: jedes kostet mindestens einen Zeichenaufruf.",
                fix="Ein Skinned Mesh schreiben: ein Gelenk je starrem Teil, Gewicht 1, ein Primitive je Material.",
            ))
    if not findings and (unreadable or not units):
        return unmeasured(_ID, _TITLE, f"GLB nicht lesbar: {', '.join(unreadable[:3])}" if unreadable else "Kein GLB gefunden.")
    return result_for(_ID, _TITLE, findings, units, "GLB-Dateien")
