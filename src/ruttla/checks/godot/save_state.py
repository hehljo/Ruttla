"""Saved dictionaries omitted from a shared fresh-game initializer.

Observed in Brauhaus Tycoon: embers survived reset and a missing save.
Only measure the direct shared reset/load pattern with a flat initializer.
Delegated clearing and intentionally persistent settings need runtime evidence.
"""
from __future__ import annotations

import re

from ruttla.core import (
    Context, Finding, SelfTestCase, Severity, Status, register, result_for,
    snippet, strip_comments, unmeasured,
)
from ._common import PLATFORM, _gd

_ID = "godot.save_dictionary_missing_reset"
_TITLE = "Gespeichertes Dictionary fehlt im gemeinsamen Anfangszustand"
_GUIDE = "CODE_QUALITY_GUIDELINES_GAMEDEV.md § Spielstand: neue Felder mit Vorgabewert"
_BASE = '''extends Node
var fuel: Dictionary = {}
var coins: int = 0
func save_game():
    var data = {
        "fuel": fuel,
        "coins": coins
    }
    file.store_string(JSON.stringify(data))
func load_game():
    _clear_state()
    if not FileAccess.file_exists(SAVE_PATH):
        return
    var parsed = JSON.parse_string(file.get_as_text())
    fuel = parsed.get("fuel", {})
func reset_game():
    _clear_state()
func _clear_state():
    coins = 0
    fuel = {}
'''
_MISSING = _BASE.replace("    fuel = {}\n", "")


@register(
    _ID, _TITLE, platform=PLATFORM, severity=Severity.WARNING, guideline=_GUIDE,
    self_tests=[
        SelfTestCase("Frischer Zustand", {"save.gd": _BASE}, Status.PASS),
        SelfTestCase("Inhalt geleert", {"save.gd": _BASE.replace("    fuel = {}", "    fuel.clear()")}, Status.PASS),
        SelfTestCase("Feld vergessen", {"save.gd": _MISSING}, Status.FAIL),
        SelfTestCase("Nur Kommentar", {"save.gd": _MISSING + "    # fuel = {}\n"}, Status.FAIL),
        SelfTestCase("Reset delegiert", {"save.gd": _MISSING + "    clear_more()\n"}, Status.UNMEASURED),
        SelfTestCase("Andere Ladefolge", {"save.gd": _MISSING.replace("_clear_state()", "init_run()")}, Status.UNMEASURED),
    ],
)
def check_save_reset(ctx: Context):
    findings, measured = [], 0
    for sf in _gd(ctx):
        if "_clear_state" not in sf.text:
            continue
        body = strip_comments(sf.text, sf.ext)
        funcs = dict(re.findall(r"(?m)^func (\w+)\(\)[^\n]*\n((?:[ \t][^\n]*\n|\n)*)", body + "\n"))
        save = funcs.get("save_game", "")
        load = funcs.get("load_game", "")
        clear = funcs.get("_clear_state", "")
        reset = funcs.get("reset_game", "")
        if not (re.match(r"\s*_clear_state\(\)\s+if not FileAccess\.file_exists\([^\n]+\):\s+return\b", load)
                and reset.lstrip().startswith("_clear_state()")
                and "JSON.stringify(" in save and clear.strip()):
            continue
        if any(not re.fullmatch(r"\w+\s*=\s*(?:\{\}|\[\]|-?\d+(?:\.\d+)?|false|true|null|\"\"|'')|\w+\.clear\(\)",
                                line.strip()) for line in clear.splitlines() if line.strip()):
            continue
        for match in re.finditer(r"(?m)^var (\w+)\s*:\s*Dictionary\s*=\s*\{\}[ \t]*$", body):
            field = match[1]
            if not (re.search(rf'(?m)^[ \t]*"{field}"\s*:\s*{field}[ \t]*,?[ \t]*$', save)
                    and re.search(rf'(?m)^[ \t]*{field}\s*=.*\.get\("{field}"\s*,\s*\{{\}}\)', load)):
                continue
            if re.search(rf"(?m)^[ \t]*(?:self\.)?{field}\b", reset):
                continue
            measured += 1
            if re.search(rf"(?m)^[ \t]*{field}(?:\s*=|\.clear\(\))", clear):
                continue
            findings.append(Finding(
                check_id=_ID, severity=Severity.WARNING, file=sf.rel,
                line=body.count("\n", 0, match.start()) + 1, evidence=snippet(match[0]),
                message=f"'{field}' wird gespeichert und geladen, fehlt aber in _clear_state(). "
                        "Beim Laden ohne Datei kann der alte Inhalt erhalten bleiben.",
                fix="Vorgabewert in _clear_state() setzen und Reset sowie Laden ohne Datei testen.",
                guideline=_GUIDE,
            ))
    if not measured:
        return unmeasured(_ID, _TITLE, "Kein direktes Dictionary mit gemeinsamem Anfangszustand messbar.", PLATFORM)
    return result_for(_ID, _TITLE, findings, measured, "Direkt gespeicherte Dictionaries mit leerem Vorgabewert", PLATFORM)
