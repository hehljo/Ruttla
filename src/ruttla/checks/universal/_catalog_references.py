"""Find literal and constructed references to localisation keys."""

from __future__ import annotations

import re
from collections import deque

_DIRECT_SEARCH_LIMIT = 16


def _template_key_patterns(text: str) -> list[re.Pattern]:
    """Schlüssel, die zur Laufzeit zusammengesetzt werden: `app.sort${x}`.

    Aus jedem Template-String wird ein Muster für das letzte Segment gebaut —
    der Katalog kennt bei verschachteltem JSON nur das Blatt. Ein Muster
    ohne mindestens drei feste Zeichen im Blatt (`overview.${key}`) passt
    auf alles und wird verworfen; es würde jede Karteileiche freisprechen.
    """
    patterns: list[re.Pattern] = []
    for m in re.finditer(r"`([\w.]*\$\{[^`]*)`", text):
        body = m.group(1)
        parts = re.split(r"\$\{[^}]*\}", body)
        if any(not re.fullmatch(r"[\w.]*", part) for part in parts):
            continue
        leaf = "\x00".join(parts).rsplit(".", 1)[-1]
        if len(leaf.replace("\x00", "")) < 3:
            continue
        rx = r"\w*".join(re.escape(piece) for piece in leaf.split("\x00"))
        patterns.append(re.compile(rf"^{rx}$"))
    return patterns


def _full_key_patterns(text: str) -> list[re.Pattern]:
    """Zusammengesetzte Schlüssel, verglichen mit dem VOLLEN Katalogschlüssel.

    `"action.%s" % x`, `"PAGE_" + x`, `f"page.{x}"` und `idle.state.${x}`. Das feste
    Präfix muss auf '.' oder '_' enden und davor mindestens drei Zeichen tragen: am vollen
    Schlüssel verglichen spricht es nur seinen eigenen Namensraum frei.
    """
    prefix = r"([A-Za-z]\w{2,}(?:\.\w+)*[._]|[A-Za-z]\w+(?:\.\w+)*[._])"
    found = set(re.findall(rf"[\"'`]{prefix}(?:%[sd]|\$\{{|\{{)", text))
    found |= set(re.findall(rf"[\"']{prefix}[\"']\s*[+&]", text))
    return [re.compile(rf"^{re.escape(p)}[\w.]+$") for p in sorted(found) if len(p) > 3]


def _literal_references(text: str, needles: set[str]) -> set[str]:
    """Find exact substrings, including overlapping matches and suffixes."""
    if len(needles) < _DIRECT_SEARCH_LIMIT:
        return {needle for needle in needles if needle in text}

    # Aho–Corasick: share prefixes and follow the longest matching suffix
    # on a miss, so large catalogues need only one pass over the source text.
    edges: list[dict[str, int]] = [{}]
    outputs: list[list[str]] = [[]]
    fallback = [0]
    for needle in needles:
        state = 0
        for char in needle:
            children = edges[state]
            if char not in children:
                children[char] = len(edges)
                edges.append({})
                outputs.append([])
                fallback.append(0)
            state = children[char]
        outputs[state].append(needle)

    queue = deque(edges[0].values())
    while queue:
        parent = queue.popleft()
        for char, child in edges[parent].items():
            state = fallback[parent]
            while state and char not in edges[state]:
                state = fallback[state]
            fallback[child] = edges[state].get(char, 0)
            outputs[child].extend(outputs[fallback[child]])
            queue.append(child)

    seen = set(outputs[0])
    state = 0
    for char in text:
        while state and char not in edges[state]:
            state = fallback[state]
        state = edges[state].get(char, 0)
        if outputs[state]:
            seen.update(outputs[state])
            if len(seen) == len(needles):
                break
    return seen
