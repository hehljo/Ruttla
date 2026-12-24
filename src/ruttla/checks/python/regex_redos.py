"""Regex-Backtracking an Leerraum: zwei Bauformen, ein Fehlerbild.

**1. Zeilenanfang + ``\\s*`` (quadratisch).**
Mit ``re.M`` ist jeder Zeilenanfang ein Startpunkt. ``\\s`` frisst auch
Zeilenumbrüche: an jedem Zeilenanfang einer Leerzeilenstrecke läuft ``\\s*``
bis an deren Ende, scheitert und versucht es am nächsten Zeilenanfang erneut.
Das ist quadratisch in der Länge der Strecke.

Belegt am 2026-10-04 an Ruttla selbst: 40 KB Leerzeilen → 2,0 s je Muster,
80 KB → 8,1 s; mit ``[ \\t]*`` 0,00 s. Ein Gate, das fremde Repos liest, hängt
damit an einer Datei voller Leerzeilen.

**2. Leerraum an beiden Rändern einer wiederholten Gruppe (exponentiell).**
In ``(?:\\s*a\\s*)+;`` darf der Leerraum zwischen zwei Durchläufen zum Ende des
einen oder zum Anfang des nächsten gehören. Scheitert der Rest des Musters,
probiert ``re`` jede Aufteilung: k Möglichkeiten je Lücke, k hoch n insgesamt.
Belegt am 2026-12-24 an Ruttla selbst: ein switch-Muster mit dieser Form hing an
einer Swift-Datei mit wenigen Dutzend Zweigen.
"""
from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass

from ruttla.core import (
    CheckResult, Context, Finding, SelfTestCase, Severity, Status,
    register, result_for, unmeasured,
)

_CHECK_ID = "python.regex_quadratic_line_start"
_TITLE = "\\s* am Zeilenanfang oder an beiden Rändern einer wiederholten Gruppe (ReDoS)"
_GUIDELINE = "GUIDELINES.md § Python regex"

# Position des flags-Arguments je re-Funktion (0-basiert).
_FLAG_POS = {"compile": 1, "search": 2, "match": 2, "fullmatch": 2, "findall": 2,
             "finditer": 2, "split": 3, "sub": 4, "subn": 4}
_INLINE_M = re.compile(r"^\(\?[aiLsux]*m[aiLsux]*\)")
_INLINE_X = re.compile(r"^\(\?[aiLmsu]*x[aiLmsux]*\)")
_UNKNOWN = "\x00"


def _literal(node: ast.AST) -> str | None:
    """Mustertext; nicht auflösbare Teile werden zu einem Platzhalter."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _literal(node.left), _literal(node.right)
        if left is None and right is None:
            return None
        return (left if left is not None else _UNKNOWN) + (right if right is not None else _UNKNOWN)
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else _UNKNOWN
                       for part in node.values)
    return None


def _has_flag(node: ast.AST | None, names: tuple[str, str]) -> bool:
    return node is not None and any(
        (isinstance(sub, ast.Attribute) and sub.attr in names)
        or (isinstance(sub, ast.Name) and sub.id in names)
        for sub in ast.walk(node))


_GROUP_OPEN = re.compile(r"\((?:\?(?::|P<\w+>|<\w+>|[aiLmsux]+:))?")
_WS_QUANT = re.compile(r"\\s[*+]")


def _after_anchor(pattern: str, j: int) -> bool:
    """Folgt nach Position ``j`` (Klammern übersprungen) ``\\s*``/``\\s+``?"""
    while j < len(pattern):
        if pattern[j] == ")":
            j += 1
            continue
        m = _GROUP_OPEN.match(pattern, j)
        if m and m.end() > j:
            j = m.end()
            continue
        break
    return bool(_WS_QUANT.match(pattern, j))


def quadratic_line_start(pattern: str, multiline: bool) -> bool:
    """Beginnt ein Zweig des Musters mit einem Zeilenanfang (``^`` unter
    MULTILINE oder ein ``\\n``) direkt gefolgt von ``\\s*``/``\\s+``?

    Nur am ANFANG eines Zweigs ist jeder Zeilenanfang ein Startpunkt; steht
    davor fester Text (``foo\\n\\s*``), gibt es nur so viele Starts wie ``foo``.
    """
    inline = _INLINE_M.match(pattern)
    i = inline.end() if inline else 0
    leading = True            # nächstes Zeichen steht am Anfang eines Zweigs
    stack: list[bool] = []    # je offene Gruppe: am Zweiganfang geöffnet?
    in_class = False
    while i < len(pattern):
        ch = pattern[i]
        if in_class:
            if ch == "\\":
                i += 2
                continue
            if ch == "]":
                in_class = False
            i += 1
            continue
        if ch == "\\":
            if leading and pattern[i + 1:i + 2] == "n" and _after_anchor(pattern, i + 2):
                return True
            leading = False
            i += 2
            continue
        if ch == "\n":
            if leading and _after_anchor(pattern, i + 1):
                return True
            leading = False
        elif ch == "^":
            if leading and multiline and _after_anchor(pattern, i + 1):
                return True
        elif ch == "(":
            m = _GROUP_OPEN.match(pattern, i)
            stack.append(leading)
            i = m.end() if m else i + 1
            continue
        elif ch == ")":
            stack.pop() if stack else None
            leading = False
        elif ch == "|":
            leading = stack[-1] if stack else True
        elif ch == "[":
            in_class = True
            j = i + 1
            if j < len(pattern) and pattern[j] == "^":
                j += 1
            if j < len(pattern) and pattern[j] == "]":
                j += 1
            i = j
            leading = False
            continue
        else:
            leading = False
        i += 1
    return False


# --- Leerraum an beiden Rändern einer wiederholten Gruppe --------------------

_SPACE = frozenset(" \t\n\r\f\v")
_ESCAPED_SPACE = {"s": _SPACE, "t": frozenset("\t"), "n": frozenset("\n"),
                  "r": frozenset("\r"), "f": frozenset("\f"), "v": frozenset("\v")}
_QUANTIFIER = re.compile(r"(?:([*+?])|\{(\d{0,9})(?:(,)(\d{0,9}))?\})([?+]?)")
_GROUP_HEAD = re.compile(r"\?(?::|P<\w+>|[aiLmsux]*(?:-[imsx]+)?:)")
_COMMENT_OR_FLAGS = re.compile(r"\(\?(?:#[^)]*(?:\)|$)|[aiLmsux]+\))")


@dataclass
class _Item:
    """Ein Musterteil. ``space`` = Leerraum, den er annimmt; ``branches`` = Gruppe.

    ``opaque``: Rand unbekannt oder ohne Rücksprung (Lookaround, Anker, atomare
    Gruppe) — dort wird nie weitergesucht, im Zweifel also nicht gemeldet.
    """

    space: frozenset[str] = frozenset()
    branches: list[list["_Item"]] | None = None
    opaque: bool = False
    low: int = 1
    many: bool = False        # Obergrenze > 1 und größer als die Untergrenze
    unbounded: bool = False
    possessive: bool = False
    # Nur Gruppen, beim Parsen einmal berechnet (sonst kubisch in der Tiefe).
    leading: frozenset[str] = frozenset()
    trailing: frozenset[str] = frozenset()
    may_be_empty: bool = False


@dataclass
class _Parser:
    pattern: str
    verbose: bool
    pos: int = 0

    def branches(self) -> list[list[_Item]]:
        out: list[list[_Item]] = [[]]
        text = self.pattern
        while self.pos < len(text) and text[self.pos] != ")":
            ch = text[self.pos]
            skip = _COMMENT_OR_FLAGS.match(text, self.pos)
            if skip:
                self.pos = skip.end()
            elif self.verbose and ch in _SPACE:
                self.pos += 1
            elif self.verbose and ch == "#":
                end = text.find("\n", self.pos)
                self.pos = len(text) if end < 0 else end + 1
            elif ch == "|":
                out.append([])
                self.pos += 1
            else:
                out[-1].append(self._quantified(self._atom()))
        return out

    def _atom(self) -> _Item:
        text = self.pattern
        ch = text[self.pos]
        self.pos += 1
        if ch == "(":
            head = _GROUP_HEAD.match(text, self.pos)
            opaque = head is None and text[self.pos:self.pos + 1] == "?"
            if head:
                self.pos = head.end()
            elif opaque:                       # (?=  (?!  (?<=  (?<!  (?>  (?(1)  (?P=x)
                self.pos += 1
            inner = self.branches()
            self.pos += 1                      # schließende Klammer
            return _Item(branches=inner, opaque=opaque,
                         leading=_edge(inner, trailing=False),
                         trailing=_edge(inner, trailing=True),
                         may_be_empty=not opaque and any(
                             all(_nullable(i) for i in branch) for branch in inner))
        if ch == "[":
            return _Item(space=self._char_class())
        if ch == "\\":
            esc = text[self.pos:self.pos + 1]
            self.pos += 1
            if esc == " ":
                return _Item(space=frozenset(" "))
            return _Item(space=_ESCAPED_SPACE.get(esc, frozenset()), opaque=esc in "AbBZz")
        return _Item(space=frozenset(ch) & _SPACE, opaque=ch in "^$" or ch == _UNKNOWN)

    def _char_class(self) -> frozenset[str]:
        """Leerraum einer Zeichenklasse; eine verneinte Klasse gilt als keiner."""
        text = self.pattern
        negated = text[self.pos:self.pos + 1] == "^"
        self.pos += negated
        found: frozenset[str] = frozenset()
        first = True
        while self.pos < len(text) and (first or text[self.pos] != "]"):
            first = False
            if text[self.pos] == "\\":
                found |= _ESCAPED_SPACE.get(text[self.pos + 1:self.pos + 2], frozenset())
                self.pos += 2
                continue
            found |= frozenset(text[self.pos]) & _SPACE
            self.pos += 1
        self.pos += 1
        return frozenset() if negated else found

    def _quantified(self, item: _Item) -> _Item:
        m = _QUANTIFIER.match(self.pattern, self.pos)
        if not m or not (m.group(1) or m.group(2) or m.group(3)):
            return item                        # "{", "{}": normale Zeichen
        self.pos = m.end()
        if m.group(1):
            item.low = 1 if m.group(1) == "+" else 0
            high = 1 if m.group(1) == "?" else None
        else:
            item.low = int(m.group(2) or 0)
            high = int(m.group(4)) if m.group(4) else None if m.group(3) else item.low
        item.unbounded = high is None
        item.many = high is None or (high > 1 and high > item.low)
        item.possessive = m.group(5) == "+"
        return item


def _nullable(item: _Item) -> bool:
    return item.low == 0 or item.may_be_empty


def _edge(branches: list[list[_Item]], *, trailing: bool) -> frozenset[str]:
    """Leerraum, den ein Rand der Gruppe in veränderlicher Menge aufnimmt."""
    found: frozenset[str] = frozenset()
    for branch in branches:
        passed = _SPACE        # was ein festes Leerzeichen davor noch durchlässt
        for item in reversed(branch) if trailing else branch:
            if item.opaque or (item.possessive and trailing):
                break
            if item.branches is not None:
                found |= passed & (item.trailing if trailing else item.leading)
            elif item.many:
                found |= passed & item.space
            if _nullable(item):
                continue
            if not item.space:
                break
            passed &= item.space
    return found


def _ambiguous(branches: list[list[_Item]], must_follow: bool) -> bool:
    for branch in branches:
        follows = must_follow
        for item in reversed(branch):
            if item.branches is not None:
                loops = item.unbounded and not item.possessive and not item.opaque
                if loops and follows and item.trailing & item.leading:
                    return True
                backtracks = not item.opaque and not item.possessive
                if _ambiguous(item.branches, follows and backtracks):
                    return True
            follows = follows or not _nullable(item)
    return False


def ambiguous_repeat(pattern: str, *, verbose: bool = False, full: bool = False) -> bool:
    """Nimmt eine unbegrenzt wiederholte Gruppe an beiden Rändern denselben
    Leerraum in veränderlicher Menge auf, und kann danach noch etwas scheitern?

    Endet das Muster mit der Gruppe, gibt es nach ihr keinen Rücksprung; das
    zählt nur bei ``full`` (``re.fullmatch``).
    """
    parser = _Parser(pattern, verbose or bool(_INLINE_X.match(pattern)))
    try:
        branches = parser.branches()
        return parser.pos >= len(pattern) and _ambiguous(branches, full)
    except RecursionError:
        return False


def _re_names(tree: ast.AST) -> tuple[set[str], dict[str, str]]:
    modules: set[str] = set()
    functions: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "re":
                    modules.add(a.asname or "re")
        elif isinstance(node, ast.ImportFrom) and node.module == "re":
            for a in node.names:
                if a.name in _FLAG_POS:
                    functions[a.asname or a.name] = a.name
    return modules, functions


def _re_function(call: ast.Call, modules: set[str], functions: dict[str, str]) -> str | None:
    fn = call.func
    if (isinstance(fn, ast.Attribute) and fn.attr in _FLAG_POS
            and isinstance(fn.value, ast.Name) and fn.value.id in modules):
        return fn.attr
    if isinstance(fn, ast.Name) and fn.id in functions:
        return functions[fn.id]
    return None


def judged_calls(text: str) -> Iterator[tuple[ast.Call, bool, bool]]:
    """Alle re-Aufrufe mit auflösbarem Literalmuster: (Aufruf, quadratischer
    Zeilenanfang, mehrdeutige Wiederholung)."""
    tree = ast.parse(text)
    modules, functions = _re_names(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _re_function(node, modules, functions)
        if name is None:
            continue
        pattern_node = node.args[0] if node.args else next(
            (k.value for k in node.keywords if k.arg == "pattern"), None)
        pattern = _literal(pattern_node) if pattern_node is not None else None
        if pattern is None:
            continue
        pos = _FLAG_POS[name]
        flags = node.args[pos] if len(node.args) > pos else next(
            (k.value for k in node.keywords if k.arg == "flags"), None)
        multiline = _has_flag(flags, ("M", "MULTILINE")) or bool(_INLINE_M.match(pattern))
        yield (node, quadratic_line_start(pattern, multiline),
               ambiguous_repeat(pattern, verbose=_has_flag(flags, ("X", "VERBOSE")),
                                full=name == "fullmatch"))


_LINE_START = (
    "Zeilenanfang (^ unter MULTILINE oder \\n) + \\s* am Musteranfang: \\s frisst Zeilenumbrüche, jeder "
    "Zeilenanfang einer Leerzeilenstrecke scannt bis zu deren Ende "
    "— quadratische Laufzeit (ReDoS) auf fremden Dateien.",
    "Nach ^ bzw. \\n nur horizontale Leerzeichen erlauben: [ \\t]* statt \\s* "
    "(bzw. [ \\t]+ statt \\s+).",
)
_REPEATED_GROUP = (
    "Wiederholte Gruppe nimmt Leerraum an beiden Rändern auf, etwa (?:\\s*a\\s*)+: jede Lücke "
    "zwischen zwei Durchläufen lässt sich beliebig aufteilen — exponentielle Laufzeit "
    "(ReDoS), sobald der Rest des Musters nicht passt.",
    "Leerraum nur an einem Rand der Gruppe lassen und den anderen vor die Gruppe "
    "ziehen: \\s*(?:a\\s*)+ statt (?:\\s*a\\s*)+.",
)


@register(
    _CHECK_ID, _TITLE, platform="python", severity=Severity.WARNING,
    guideline=_GUIDELINE,
    tags=("redos", "performance", "security"),
    references=("https://docs.python.org/3/library/re.html#re.MULTILINE",),
    rationale=("With re.MULTILINE every line start is a match start. \\s also matches "
               "newlines, so ^\\s* at each line of a blank-line run scans to the run's "
               "end before failing: quadratic time. Measured on this repo: 40 KB of "
               "blank lines took 2.0 s per pattern, 80 KB 8.1 s; [ \\t]* took 0.00 s. "
               "A repeated group that accepts whitespace at both edges, (?:\\s*a\\s*)+, can "
               "split every gap between two iterations in many ways: exponential time once "
               "the rest of the pattern fails. Only literal patterns are judged; a group at "
               "the very end of the pattern cannot fail afterwards and is reported for "
               "re.fullmatch only."),
    self_tests=[
        SelfTestCase(
            name="compile mit re.M",
            files={"a.py": "import re\nP = re.compile(r'^\\s*class_name\\s+X', re.MULTILINE)\n"},
            expect=Status.FAIL, expect_finding_contains="MULTILINE",
        ),
        SelfTestCase(
            name="Inline-(?m) in search",
            files={"a.py": "import re\ndef f(t):\n    return re.search(r'(?m)^\\s*@tool\\b', t)\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="flags als Schlüsselwort und \\s+",
            files={"a.py": "import re\ndef f(t):\n    return re.findall(r'^\\s+x', t, flags=re.M)\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Alias-Import und zusammengesetztes Muster",
            files={"a.py": ("from re import compile as c, escape, M\n"
                            "def f(v):\n    return c(r'^\\s*' + escape(v) + r'\\s*=', M)\n")},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="zweiter Zweig einer Alternation, Gruppe davor",
            files={"a.py": "import re as rx\nP = rx.compile(r'foo|^(?:\\s*)bar', rx.M)\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="(?:^|\\n)\\s* auch ohne MULTILINE",
            files={"a.py": ("import re\nP = re.compile(r'(?:^|\\n)\\s*(?:def\\s+test_\\w+)'"
                            " + '|' + re.escape('x'))\n")},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="\\n mitten im Muster nach festem Text",
            files={"a.py": "import re\nP = re.compile(r'foo\\n\\s*bar')\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="[ \\t]* ist der Fix",
            files={"a.py": "import re\nP = re.compile(r'^[ \\t]*class_name\\s+X', re.MULTILINE)\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="ohne MULTILINE ankert ^ nur am Anfang",
            files={"a.py": ("import re\nP = re.compile(r'^[ \\t]*x', re.M)\n"
                            "def f(line):\n    return re.match(r'^\\s*func\\s+', line)\n")},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="^ in Zeichenklasse und maskiertes ^",
            files={"a.py": ("import re\nA = re.compile(r'x[^\\s*]', re.M)\n"
                            "B = re.compile(r'\\^\\s*', re.M)\nC = re.compile(r'[]^]\\s*', re.M)\n")},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="\\s erst nach Text am Zeilenanfang",
            files={"a.py": "import re\nP = re.compile(r'^foo\\s*=\\s*1', re.M)\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name='Gruppe mit \\s* an beiden Rändern (Anlassfall, f-String)',
            files={"a.py": 'import re\nV = r"\\w+\\.\\w+"\nP = re.compile(\n    rf"\\s*switch\\s+self\\s*\\{{"\n    rf"(?:\\s*(?:case\\s+\\.\\w+|default)\\s*:\\s*(?:return\\s+)?{V}\\s*)+"\n    r"\\}\\s*")\n'},
            expect=Status.FAIL,
            expect_finding_contains="beiden Rändern",
        ),
        SelfTestCase(
            name='Randleerraum in verschiedenen Zweigen, Klasse statt \\s',
            files={"a.py": "import re\nP = re.compile(r'(?:[ \\t]*a|b\\s+)*;')\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name='wiederholte Gruppe am Musterende unter fullmatch',
            files={"a.py": "import re\ndef f(t):\n    return re.fullmatch(r'(\\s*\\w,\\s*)+', t)\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name='Leerraum nur an einem Rand ist der Fix',
            files={"a.py": "import re\nP = re.compile(r'\\s*(?:a\\s*)+;')\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name='Zeilenumbruch trennt die beiden Ränder',
            files={"a.py": "import re\nP = re.compile(r'(?:[ \\t]*a[ \\t]*\\n)+;')\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name='begrenzte, atomare und possessive Wiederholung',
            files={"a.py": "import re\nA = re.compile(r'(?:\\s*a\\s*)?;')\nB = re.compile(r'(?>(?:\\s*a\\s*)+);')\nC = re.compile(r'(?:\\s*a\\s*)++;')\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name='Gruppe am Musterende scheitert nicht mehr',
            files={"a.py": "import re\nP = re.compile(r'x(?:\\s*,\\s*a\\s*)*')\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name='Leerraum im VERBOSE-Muster ist kein Muster',
            files={"a.py": "import re\nP = re.compile(r'(?: [ ]* a  # \\s*)+\\n )+ ;', re.X)\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_regex_quadratic_line_start(ctx: Context) -> CheckResult:
    """Literal re patterns: whitespace after a line start or at both edges of a repeated group."""
    findings: list[Finding] = []
    units = 0
    # Auch Regel-/Testdefinitionsdateien: deren Regex läuft wirklich. Muster in
    # Selbsttest-Strings sind keine Aufrufe und zählen deshalb nicht.
    for source in ctx.files_including_rules(".py"):
        try:
            calls = list(judged_calls(source.text))
        except SyntaxError:
            continue
        for node, line_start, repeated in calls:
            units += 1
            evidence = (ast.get_source_segment(source.text, node.args[0]) or "")[:120] \
                if node.args else "re-Aufruf"
            for bad, (message, fix) in ((line_start, _LINE_START), (repeated, _REPEATED_GROUP)):
                if bad:
                    findings.append(Finding(
                        check_id=_CHECK_ID, severity=Severity.WARNING, message=message,
                        file=source.rel, line=node.lineno, evidence=evidence, fix=fix,
                        guideline=_GUIDELINE))
    if not units:
        return unmeasured(_CHECK_ID, _TITLE,
                          "Kein re-Aufruf mit Literalmuster gefunden.",
                          platform="python")
    return result_for(_CHECK_ID, _TITLE, findings, units, label="Muster", platform="python")
