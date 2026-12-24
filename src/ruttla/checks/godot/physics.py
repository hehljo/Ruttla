"""Godot hitbox, movement and moving-target checks, split without behavior changes."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from ruttla.core import (
    Context, CheckResult, Finding, Severity, Status, SelfTestCase,
    register, unmeasured, result_for, snippet, strip_comments,
)

from ._common import PLATFORM, _gd


@register(
    "godot.instant_hitbox_overlapping_bodies",
    "Kurzlebige Hitbox nutzt get_overlapping_bodies() statt PhysicsDirectSpaceState2D.intersect_shape()",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
    self_tests=[
        SelfTestCase(
            name="Hitbox mit get_overlapping_bodies nach await physics_frame",
            files={
                "scripts/whip.gd": (
                    "extends Node2D\n"
                    "func strike():\n"
                    "\tvar a = Area2D.new()\n"
                    "\tawait get_tree().physics_frame\n"
                    "\tfor b in a.get_overlapping_bodies():\n"
                    "\t\tb.take_damage(10)\n"
                )
            },
            expect=Status.FAIL,
            expect_finding_contains="get_overlapping_bodies",
        ),
        SelfTestCase(
            name="Legitimer get_overlapping_bodies Aufruf ohne await",
            files={
                "scripts/zone.gd": (
                    "extends Area2D\n"
                    "func check_occupants():\n"
                    "\tvar count = get_overlapping_bodies().size()\n"
                )
            },
            expect=Status.PASS,
        ),
    ],
)
def check_instant_hitbox_query(ctx: Context) -> CheckResult:
    """In Godot 4 führt get_overlapping_bodies() bei kurzlebigen Hitboxen (wie
    Peitschen-Hieben oder Explosionen) regelmäßig zu Null-Treffern, weil neu erzeugte
    Area2Ds auf bereits überlappende Körper erst nach mehreren Simulations-Ticks reagieren.
    Lösung: Sofortige, synchrone Kollisionsabfrage über
    PhysicsDirectSpaceState2D.intersect_shape(PhysicsShapeQueryParameters2D)."""
    title = "Kurzlebige Hitbox nutzt get_overlapping_bodies() statt intersect_shape()"
    files = _gd(ctx)
    if not files:
        return unmeasured("godot.instant_hitbox_overlapping_bodies", title,
                          "Keine GDScript-Dateien gefunden.", PLATFORM)

    await_physics = re.compile(r"await\s+get_tree\(\)\.physics_frame")
    overlap_pat = re.compile(r"\.get_overlapping_bodies\(\)")

    findings: list[Finding] = []
    measured = 0

    for sf in files:
        body = strip_comments(sf.text, sf.ext)
        if "get_overlapping_bodies" not in body:
            continue
        measured += 1
        lines = sf.lines
        for idx, line in enumerate(lines, start=1):
            if overlap_pat.search(line):
                # Prüfen, ob in den vorherigen 5 Zeilen ein await physics_frame stand (typisches Hitbox-Muster)
                start_window = max(0, idx - 6)
                preceding_text = "\n".join(lines[start_window:idx])
                if await_physics.search(preceding_text):
                    findings.append(Finding(
                        check_id="godot.instant_hitbox_overlapping_bodies",
                        severity=Severity.WARNING,
                        message="Hitbox nutzt 'get_overlapping_bodies()' nach 'await physics_frame' — reagiert bei neuen Area2Ds unzuverlässig.",
                        file=sf.rel,
                        line=idx,
                        evidence=snippet(line),
                        fix="Nutze PhysicsDirectSpaceState2D.intersect_shape(PhysicsShapeQueryParameters2D) für synchrone Treffererfassung.",
                        guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
                    ))

    if measured == 0:
        return unmeasured("godot.instant_hitbox_overlapping_bodies", title,
                          "Keine get_overlapping_bodies()-Aufrufe gefunden.", PLATFORM)
    return result_for("godot.instant_hitbox_overlapping_bodies", title, findings, measured,
                      "Hitbox-Abfragen", PLATFORM)


@register(
    "godot.physics_movement_in_process",
    "Area2D oder Physics-Knoten wird in _process() bewegt (verursacht Kollisionstunneln)",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
    self_tests=[
        SelfTestCase(
            name="Area2D in _process bewegt",
            files={
                "scripts/bullet.gd": (
                    "extends Area2D\n"
                    "func _process(delta):\n"
                    "\tglobal_position += dir * speed * delta\n"
                )
            },
            expect=Status.FAIL,
            expect_finding_contains="Kollisionstunneln",
        ),
        SelfTestCase(
            name="Area2D in _physics_process bewegt",
            files={
                "scripts/bullet.gd": (
                    "extends Area2D\n"
                    "func _physics_process(delta):\n"
                    "\tglobal_position += dir * speed * delta\n"
                )
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Area2D mit _process ohne Positionsbewegung",
            files={
                "scripts/area.gd": (
                    "extends Area2D\n"
                    "func _process(delta):\n"
                    "\trotation += 1.0 * delta\n"
                )
            },
            expect=Status.PASS,
        ),
    ],
)
def check_physics_movement_in_process(ctx: Context) -> CheckResult:
    """In Godot läuft _process() auf variablen Render-Frames, während der Physikserver
    diskret im festen Takt (z. B. 60 Hz) simuliert. Wenn Area2D-Projektile oder
    Kollisionskörper ihre Position in _process() verändern, interpoliert der Physikserver
    stale Koordinaten und schnelle Projektile (ab ca. 300 px/s) tunneln ohne Treffer
    durch gegnerische Hitboxen.
    Lösung: Positionsaktualisierungen zwingend in _physics_process(delta) ausführen."""
    title = "Area2D oder Physics-Knoten wird in _process() bewegt"
    files = _gd(ctx)
    if not files:
        return unmeasured("godot.physics_movement_in_process", title,
                          "Keine GDScript-Dateien gefunden.", PLATFORM)

    physics_base = re.compile(r"^[ \t]*extends\s+(Area2D|Area3D|CharacterBody2D|CharacterBody3D|RigidBody2D|RigidBody3D)", re.MULTILINE)
    func_process = re.compile(r"^\s*func\s+_process\s*\([^)]*\)")
    func_any = re.compile(r"^\s*func\s+\w+\s*\(")
    pos_move = re.compile(r"\b(?:global_)?position\s*[\+\-\*\/]?=|\btranslate\s*\(")

    findings: list[Finding] = []
    measured = 0

    for sf in files:
        body = strip_comments(sf.text, sf.ext)
        if not physics_base.search(body):
            continue
        if "_process" not in body:
            continue

        measured += 1
        lines = sf.lines
        in_process = False
        process_indent = 0

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            if func_process.search(line):
                in_process = True
                process_indent = len(line) - len(line.lstrip())
                continue

            if in_process:
                # Prüfen, ob eine neue Funktion auf gleicher/höherer Ebene beginnt
                if func_any.search(line):
                    curr_indent = len(line) - len(line.lstrip())
                    if curr_indent <= process_indent:
                        in_process = False
                        continue

                if pos_move.search(line):
                    findings.append(Finding(
                        check_id="godot.physics_movement_in_process",
                        severity=Severity.WARNING,
                        message="Kollisions-Knoten (Area2D/Body) bewegt Position in '_process()' — führt zu Kollisionstunneln und verpassten Treffern.",
                        file=sf.rel,
                        line=idx,
                        evidence=snippet(line),
                        fix="Bewege das Projektil/den Körper in '_physics_process(delta)' für synchrone Kollisionsberechnung.",
                        guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
                    ))

    if measured == 0:
        return unmeasured("godot.physics_movement_in_process", title,
                          "Keine Physics-/Area-Knoten mit _process()-Funktionen gefunden.", PLATFORM)
    return result_for("godot.physics_movement_in_process", title, findings, measured,
                      "Physics-Knoten mit _process()", PLATFORM)


@register(
    "godot.tween_moving_target_position",
    "tween_property() nutzt *.global_position eines Zielknotens für Verfolgung (friert Koordinate statisch ein)",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
    self_tests=[
        SelfTestCase(
            name="Tween auf player.global_position",
            files={
                "scripts/boomerang.gd": (
                    "extends Node2D\n"
                    "func return_home():\n"
                    "\ttween.tween_property(self, \"global_position\", player.global_position, 0.5)\n"
                )
            },
            expect=Status.FAIL,
            expect_finding_contains="global_position",
        ),
        SelfTestCase(
            name="Tween auf feste Zielkoordinate",
            files={
                "scripts/bullet.gd": (
                    "extends Node2D\n"
                    "func launch():\n"
                    "\ttween.tween_property(self, \"global_position\", target_pos, 0.5)\n"
                )
            },
            expect=Status.PASS,
        ),
    ],
)
def check_tween_moving_target_position(ctx: Context) -> CheckResult:
    """In Godot wertet tween.tween_property(..., target_node.global_position) den
    Positionswert genau einmal zum Zeitpunkt des Aufrufs aus. Wenn sich das Ziel
    (z. B. der Spieler) während der Animation bewegt, steuert der Tween die verlassene
    Koordinate an statt dem bewegten Ziel zu folgen.
    Lösung: Dynamisches Tracking in _physics_process(delta) über Richtungsvektoren."""
    title = "tween_property() auf dynamische Knoten-Position für Zielverfolgung"
    files = _gd(ctx)
    if not files:
        return unmeasured("godot.tween_moving_target_position", title,
                          "Keine GDScript-Dateien gefunden.", PLATFORM)

    tween_target_pos = re.compile(
        r'tween_property\s*\(\s*[^,]+,\s*"(?:global_)?position"\s*,\s*(?:player|target|enemy|body)\.(?:global_)?position\b'
    )

    findings: list[Finding] = []
    measured = 0

    for sf in files:
        if "tween_property" not in sf.text:
            continue
        measured += 1
        lines = sf.lines
        for idx, line in enumerate(lines, start=1):
            if tween_target_pos.search(line):
                findings.append(Finding(
                    check_id="godot.tween_moving_target_position",
                    severity=Severity.WARNING,
                    message="tween_property() liest *.position des Zielknotens statisch aus — folgt bewegten Zielen nicht dynamisch.",
                    file=sf.rel,
                    line=idx,
                    evidence=snippet(line),
                    fix="Nutze dynamisches Tracking in '_physics_process(delta)' statt einer statischen Tween-Position.",
                    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
                ))

    if measured == 0:
        return unmeasured("godot.tween_moving_target_position", title,
                          "Keine tween_property()-Aufrufe gefunden.", PLATFORM)
    return result_for("godot.tween_moving_target_position", title, findings, measured,
                      "Tween-Positionsaufrufe", PLATFORM)


@register(
    "godot.scaled_collision_shape",
    "Skalierter CollisionShape2D/3D-Knoten in Szene (verzerrt Physik & NavMesh)",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
    self_tests=[
        SelfTestCase(
            name="ungeskalierter CollisionShape2D",
            files={"scenes/pond.tscn": '[gd_scene format=3]\n[node name="Col" type="CollisionShape2D" parent="."]\nposition = Vector2(10, 20)\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="explizite Einheits-Skalierung",
            files={"scenes/pond.tscn": '[gd_scene format=3]\n[node name="Col" type="CollisionShape2D" parent="."]\nscale = Vector2(1, 1)\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="ungleichmäßig skalierter CollisionShape2D",
            files={"scenes/pond.tscn": '[gd_scene format=3]\n[node name="Col" type="CollisionShape2D" parent="."]\nscale = Vector2(2.1, 1.5)\n'},
            expect=Status.FAIL,
            expect_finding_contains="scale",
        ),
        SelfTestCase(
            name="skalierter CollisionShape3D",
            files={"scenes/box.tscn": '[gd_scene format=3]\n[node name="Col3D" type="CollisionShape3D" parent="."]\nscale = Vector3(1, 2, 1)\n'},
            expect=Status.FAIL,
            expect_finding_contains="scale",
        ),
        SelfTestCase(
            name="Szene ohne CollisionShape ungemessen",
            files={"scenes/ui.tscn": '[gd_scene format=3]\n[node name="Root" type="Control"]\nscale = Vector2(2, 2)\n'},
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_scaled_collision_shape(ctx: Context) -> CheckResult:
    """In Godot verzerren skalierte CollisionShape2D/3D-Knoten runde und
    kapselbasierte Kollisionsformen bei NavigationPolygon-Baking und Physikqueries."""
    title = "Skalierter CollisionShape2D/3D-Knoten in Szene (verzerrt Physik & NavMesh)"
    scenes = list(ctx.files(".tscn"))
    if not scenes:
        return unmeasured("godot.scaled_collision_shape", title,
                          "Keine .tscn-Szenendateien gefunden.", PLATFORM)

    node_hdr = re.compile(r'^\[node\b[^\n]*\btype="(CollisionShape(?:2D|3D))"')
    node_name_rx = re.compile(r'\bname="([^"]+)"')
    section_rx = re.compile(r'^\[')
    scale_rx = re.compile(r'^[ \t]*scale\s*=\s*Vector[23]\(\s*([^)]+)\s*\)')

    findings: list[Finding] = []
    measured = 0

    for sf in scenes:
        lines = sf.lines
        idx = 0
        while idx < len(lines):
            hm = node_hdr.search(lines[idx])
            if not hm:
                idx += 1
                continue
            measured += 1
            shape_cls = hm.group(1)
            nm = node_name_rx.search(lines[idx])
            node_name = nm.group(1) if nm else shape_cls
            idx += 1
            while idx < len(lines) and not section_rx.match(lines[idx]):
                sm = scale_rx.match(lines[idx])
                if sm:
                    try:
                        vals = [float(p.strip()) for p in sm.group(1).split(",") if p.strip()]
                    except ValueError:
                        vals = []
                    if vals and any(abs(v - 1.0) > 0.001 for v in vals):
                        findings.append(Finding(
                            check_id="godot.scaled_collision_shape",
                            severity=Severity.WARNING,
                            message=f"{shape_cls} '{node_name}' ist skaliert ({snippet(lines[idx].strip())}) — verzerrt Kollisions- und NavMesh-Formen.",
                            file=sf.rel,
                            line=idx + 1,
                            evidence=snippet(lines[idx]),
                            fix="Skalierung am CollisionShape auf 1 belassen und stattdessen radius/size/height am Shape anpassen.",
                            guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
                        ))
                idx += 1

    if measured == 0:
        return unmeasured("godot.scaled_collision_shape", title,
                          "Keine CollisionShape2D/3D-Knoten gefunden.", PLATFORM)
    return result_for("godot.scaled_collision_shape", title, findings, measured,
                      "CollisionShape-Knoten", PLATFORM)


@register(
    "godot.navpoly_cell_size_mismatch",
    "NavigationPolygon.cell_size weicht ohne map_set_cell_size() von der NavigationMap ab",
    platform=PLATFORM,
    severity=Severity.WARNING,
    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
    self_tests=[
        SelfTestCase(
            name="passender default_cell_size in project.godot",
            files={
                "project.godot": "[navigation]\n2d/default_cell_size=8.0\n",
                "scripts/level.gd": "extends Node2D\nfunc bake():\n\tvar poly := NavigationPolygon.new()\n\tpoly.cell_size = 8.0\n",
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="explizites map_set_cell_size im Code",
            files={
                "project.godot": "[application]\nconfig/name=\"Nav\"\n",
                "scripts/level.gd": "extends Node2D\nfunc bake(nav_map: RID):\n\tvar poly := NavigationPolygon.new()\n\tpoly.cell_size = 8.0\n\tNavigationServer2D.map_set_cell_size(nav_map, poly.cell_size)\n",
            },
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="cell_size 8.0 ohne Kartenabgleich schlägt fehl",
            files={
                "project.godot": "[application]\nconfig/name=\"Nav\"\n",
                "scripts/level.gd": "extends Node2D\nfunc bake():\n\tvar poly := NavigationPolygon.new()\n\tpoly.cell_size = 8.0\n",
            },
            expect=Status.FAIL,
            expect_finding_contains="cell_size",
        ),
        SelfTestCase(
            name="abweichender Wert trotz default_cell_size schlägt fehl",
            files={
                "project.godot": "[navigation]\n2d/default_cell_size=4.0\n",
                "scripts/level.gd": "extends Node2D\nfunc bake():\n\tvar poly := NavigationPolygon.new()\n\tpoly.cell_size = 8.0\n",
            },
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="ohne NavigationPolygon ungemessen",
            files={
                "project.godot": "[application]\nconfig/name=\"NoNav\"\n",
                "scripts/grid.gd": "extends Node2D\nfunc f():\n\tgrid.cell_size = 8.0\n",
            },
            expect=Status.UNMEASURED,
        ),
    ],
)
def check_navpoly_cell_size_mismatch(ctx: Context) -> CheckResult:
    """In Godot 4.x verweigert NavigationServer2D jede Kartenabfrage still
    ((0, 0) / []), sobald NavigationPolygon.cell_size von map_get_cell_size() abweicht."""
    title = "NavigationPolygon.cell_size weicht ohne map_set_cell_size() von der NavigationMap ab"
    all_files = ctx.all_files()
    roots = sorted((str(PurePosixPath(sf.rel).parent) for sf in all_files
                    if PurePosixPath(sf.rel).name == "project.godot"), key=len, reverse=True)
    if not roots:
        return unmeasured("godot.navpoly_cell_size_mismatch", title,
                          "Keine project.godot gefunden.", PLATFORM)

    projects_by_root = {
        str(PurePosixPath(sf.rel).parent): sf for sf in all_files
        if PurePosixPath(sf.rel).name == "project.godot"
    }
    gd_by_root: dict[str, list] = {r: [] for r in roots}
    for sf in _gd(ctx):
        owner = next((r for r in roots if r == "." or sf.rel.startswith(r + "/")), None)
        if owner is not None:
            gd_by_root[owner].append(sf)

    cell_assign = re.compile(r'^[ \t]*(?:\w+\.)?cell_size\s*=\s*(\d+(?:\.\d+)?)\b', re.M)
    map_cell_cfg = re.compile(r'^[ \t]*2d/default_cell_size\s*=\s*(\d+(?:\.\d+)?)\b', re.M)

    findings: list[Finding] = []
    measured = 0

    for root in roots:
        pf = projects_by_root[root]
        sections = re.split(r"(?m)^[ \t]*\[([^]\n]+)\]\s*$", strip_comments(pf.text, pf.ext))
        nav_sec = next((sections[i + 1] for i in range(1, len(sections), 2) if sections[i] == "navigation"), "")
        m_default = map_cell_cfg.search(nav_sec)
        map_cell = float(m_default.group(1)) if m_default else 1.0

        scripts = [(sf, strip_comments(sf.text, sf.ext)) for sf in gd_by_root[root]]
        has_runtime_sync = any("map_set_cell_size(" in body for _, body in scripts)
        for sf, body in scripts:
            if "NavigationPolygon" not in body:
                continue
            for m in cell_assign.finditer(body):
                measured += 1
                poly_cell = float(m.group(1))
                if has_runtime_sync or abs(poly_cell - map_cell) <= 0.01:
                    continue
                line = sf.line_of(m.start())
                findings.append(Finding(
                    check_id="godot.navpoly_cell_size_mismatch",
                    severity=Severity.WARNING,
                    message=f"NavigationPolygon.cell_size = {poly_cell:g} weicht vom Kartenstandard {map_cell:g} ab ohne NavigationServer2D.map_set_cell_size().",
                    file=sf.rel,
                    line=line,
                    evidence=snippet(sf.lines[line - 1]),
                    fix=f"[navigation] 2d/default_cell_size={poly_cell:g} in project.godot setzen und NavigationServer2D.map_set_cell_size(nav_map, poly.cell_size) beim Bake aufrufen.",
                    guideline="CODE_QUALITY_GUIDELINES_GAMEDEV.md § Physik",
                ))

    if measured == 0:
        return unmeasured("godot.navpoly_cell_size_mismatch", title,
                          "Keine literalen NavigationPolygon.cell_size-Zuweisungen gefunden.", PLATFORM)
    return result_for("godot.navpoly_cell_size_mismatch", title, findings, measured,
                      "NavigationPolygon.cell_size-Zuweisungen", PLATFORM)
