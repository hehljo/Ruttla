#!/usr/bin/env python3
"""Prüft docs/audits/fix-sources.tsv: jede Quelle eines `fix:`-Textes.

Ohne Schalter nur offline: Spalten, bekannte Check-IDs, https-Quelle.
Mit --allow-network wird jede Seite geladen und auf die Belegbegriffe
durchsucht. Belegt ist damit, dass die Quelle die API nennt, nicht dass der
fix-Text sachlich richtig ist; das bleibt Durchsicht.

Exit 0 belegt · 1 Begriff fehlt oder Liste ungültig · 2 nicht gemessen
(Seite nicht ladbar oder leer).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import html
import json
from pathlib import Path
import re
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LISTE = ROOT / "docs/audits/fix-sources.tsv"
IDS = ROOT / "tests/golden/check_ids.txt"
APPLE = "https://developer.apple.com/"
# Weniger sichtbarer Text ist eine Hülle, die erst JavaScript füllt.
MIN_TEXT = 150


def read_rows(text: str) -> list[list[str]]:
    return [line.split("\t") for line in text.splitlines()
            if line.strip() and not line.startswith("#")]


def offline_errors(rows: list[list[str]], known: set[str]) -> list[str]:
    errors = [] if rows else ["Liste ist leer"]
    for row in rows:
        if len(row) != 4 or not all(cell.strip() for cell in row):
            errors.append(f"{row[0]}: vier gefüllte Spalten erwartet")
        elif row[0] not in known:
            errors.append(f"{row[0]}: unbekannte Check-ID")
        elif not row[3].startswith("https://"):
            errors.append(f"{row[0]}: Quelle ist keine https-Adresse")
    return errors


def data_url(url: str) -> str:
    """Apples Doku-Seiten sind JavaScript; der Text liegt als JSON daneben."""
    if url.startswith(APPLE) and "/documentation/" in url or "/human-interface-guidelines/" in url:
        return APPLE + "tutorials/data/" + url.removeprefix(APPLE).rstrip("/") + ".json"
    if url.startswith("https://docs.swift.org/swift-book/documentation/"):
        return url.replace("/documentation/", "/data/documentation/", 1).rstrip("/") + ".json"
    return url


def page_text(raw: str, is_json: bool) -> str:
    if is_json:
        parts: list[str] = []

        def walk(node: object) -> None:
            if isinstance(node, dict):
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
            elif isinstance(node, str):
                parts.append(node)

        walk(json.loads(raw))
        return " ".join(parts)
    raw = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", "", raw)))


def missing_terms(text: str, terms: str) -> list[str]:
    return [term for term in terms.split(" ; ") if term not in text]


def fetch(url: str) -> str | None:
    target = data_url(url)
    request = urllib.request.Request(target, headers={"User-Agent": "Mozilla/5.0 (doc-check)"})
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            text = page_text(answer.read().decode("utf-8", "replace"), target.endswith(".json"))
    except (OSError, ValueError):
        return None
    return text if len(text) >= MIN_TEXT else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-network", action="store_true")
    args = parser.parse_args(argv)
    rows = read_rows(LISTE.read_text(encoding="utf-8"))
    errors = offline_errors(rows, set(IDS.read_text(encoding="utf-8").split()))
    if errors:
        print("\n".join(errors))
        return 1
    if not args.allow_network:
        print(f"{len(rows)} Quellen formal in Ordnung; Inhalt nicht gemessen (--allow-network)")
        return 0
    urls = sorted({row[3] for row in rows})
    with ThreadPoolExecutor(16) as pool:
        pages = dict(zip(urls, pool.map(fetch, urls)))
    failed = unmeasured = 0
    for check_id, _claim, terms, url in rows:
        text = pages[url]
        if text is None:
            unmeasured += 1
            print(f"NICHT GEMESSEN {check_id} {url}")
        elif gone := missing_terms(text, terms):
            failed += 1
            print(f"FEHLT {check_id} {gone} {url}")
    print(f"{len(rows)} Einträge, {len(rows) - failed - unmeasured} belegt, "
          f"{failed} ohne Beleg, {unmeasured} nicht gemessen")
    return 1 if failed else 2 if unmeasured else 0


if __name__ == "__main__":
    sys.exit(main())
