# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Dieses Repo ist das **tokenfreie Quality Gate**. Es hat genau einen Zweck: ein
Fehlerbild, das einmal aufgetreten ist, ab dann ohne LLM abzufangen.

Bedienung und Profil: `README.md`. Invarianten, Änderungsklassen und
Mergebedingungen: `AGENTS.md`. Hier stehen Befehle, Aufbau und **was zu tun ist,
wenn ein Fehler hereinkommt**.

---

## Befehle

Python ≥ 3.11, Laufzeit nur Standardbibliothek (ADR-0002: `dependencies` bleibt
leer). Die Engine wird nach Änderungen unter `engine/` neu gebaut.

```bash
cargo build --locked --manifest-path engine/Cargo.toml   # Engine (Debug genügt)

python3 -m unittest discover -s tests                         # ganze Suite
python3 -m unittest discover -s tests -p 'test_catalog.py'    # ein Modul
python3 -m unittest discover -s tests -k test_registry_ids_are_frozen   # ein Test

python3 -m ruttla --self-test                                 # alle Proben, beide Richtungen
engine/target/debug/ruttla-engine selftest --rules src/ruttla/rules --rule CHECK_ID
python3 -m ruttla rule test src/ruttla/rules/<plattform>/CHECK_ID.toml   # Zulassung einer Regel
python3 -m ruttla /pfad --check CHECK_ID --format agent       # ein Check gegen ein Projekt
python3 -m ruttla --explain CHECK_ID

python3 -m ruttla . --strict --format agent                   # Selbstscan wie in der CI
ruff check .
python3 scripts/engine_gate.py --require                      # Rust: Toolchain, Platz, cargo test, Differenz-Gate
```

Die Suite dauert seriell mehrere Minuten. Module lassen sich parallel starten;
`test_engine_declarative` und `test_rulekit` enthalten Zeitgrenzen von 10 s und
werden unter Last rot. So ein Befund zählt erst, wenn er allein wiederholt rot ist.
`test_rulekit` braucht mit dem Debug-Build bis 5,6 s Rechenzeit je Scan, mit dem Release-Build 0,7 s: unter Last
`RUTTLA_ENGINE_BIN=$PWD/engine/target/release/ruttla-engine` setzen.

Pre-Commit-Hook einmal je Klon einschalten: `git config core.hooksPath .githooks`. Er prüft
Selbsttest, Zählwerte und die Zulassung geänderter deklarativer Regeln.

---

## Aufbau

Ablauf eines Laufs: `cli.py` → `config.py` (Profil vollständig validieren) →
`discovery.py` (Dateiinventar, Excludes, Git-Ignore, Größenlimit) →
`platforms.py` + `platforms.toml` (Projektwurzeln erkennen) → `engine.py`
(Auswahl, Ausführung, Blockier-Regel, Exit-Code) → `reporting/`. Alle Reporter
lesen dasselbe Ergebnismodell aus `models.py`.

**Zwei Regelarten, eine Registry.** Python-Checks melden sich per `@register`
an (`registry.py`), Module unter `checks/` werden automatisch geladen, außer
der Name beginnt mit `_`. Deklarative Regeln unter `rules/` liest
`declarative.py` nur als Metadaten und Proben; ausgeführt werden sie
ausschließlich von `ruttla-engine` (Rust). Eine ID darf nie in beiden Formen
existieren.

| Stolperstelle | Was gilt |
|---|---|
| Engine fehlt | Deklarative Regeln sind dann *nicht gemessen*, nicht grün. Ohne `RUTTLA_ENGINE_BIN` und installiertes Binary zählt der jüngste Build unter `engine/target/` |
| `ruttla/engine.py` ≠ `engine/` | Das erste ist die Python-Ablaufsteuerung, das zweite die Rust-Engine |
| Inventar, Git-Ignore, Kommentar-Entfernung | In Python **und** Rust vorhanden. Eine Änderung gehört in beide; `scripts/engine_diff.py` vergleicht sie |
| `ctx.files()` | Lässt Dateien aus, die selbst Prüfregeln oder Testfälle definieren. `ctx.files_including_rules()` nimmt sie mit |
| Plattformsicht | Ein Check sieht nur Dateien, die keiner anderen Plattform gehören; `universal` sieht alles |
| Nichts zu prüfen | `unmeasured(…)` zurückgeben, nie `ok(…)` mit null Einheiten |
| `master_gate.py`, `core.py` | Nur Kompatibilitäts-Shims. Regelmodule importieren nie aus `core` |

Entscheidungen mit Begründung: `docs/decisions/ADR-*.md`. Regelformat und
Portierung: `docs/RULE_FORMAT.md`. Öffentliche Verträge: `docs/CONTRACTS.md`.

---

## Neue Check-ID: diese Stellen ziehen mit

Der Selbsttest allein genügt nicht; bis auf den Changelog hat jede dieser Stellen einen eigenen Test
oder ein eigenes `--check`.

| Stelle | Handgriff |
|---|---|
| `tests/golden/check_ids.txt` | ID sortiert eintragen. Entfernte IDs nach `check_ids_removed.txt` |
| `guideline` der Regel | Muss auf eine Familie in `catalog.py` (`GUIDELINE_FAMILIES`) passen, deren Anker in `docs/GUIDELINES.md` existiert |
| `docs/RULES.md` | `python3 scripts/gen_rule_docs.py`, nie von Hand |
| `tests/golden/engine_corpus.json` | Nur deklarative Regeln: `python3 scripts/diff_corpus.py --write`, auch nach geänderten Mustern oder Proben. Den Diff lesen, er zeigt jede geänderte Fundstelle |
| Zählwerte in README, STATUS, `docs/` | `python3 scripts/gen_counts.py`, danach `--check`. Prüft der Pre-Commit-Hook, nicht die CI |
| Jeder `[[match.exclude]]` | Braucht eine PASS-Probe, die ohne ihn rot wird, sonst lehnt `ruttla rule test` die Regel ab |
| `CHANGELOG.md` | Eintrag |
| Belege in Kommentaren und Proben | Keine privaten Projektnamen, das Repo ist öffentlich. `tests/test_provenance.py` nennt nur Datei und Hash |
| Modulgröße | Unter 1000 Zeilen je Python-Datei |

---

## 🔴 Ein gemeldeter Fehler wird EINGEPFLEGT, nicht repariert

**Wenn der User einen Build-Fehler, Compilerfehler, Laufzeitfehler oder Absturz
aus irgendeinem Projekt hierher meldet, ist die Aufgabe der CHECK — nicht der
Fix im fremden Code.**

Der Fix im Projekt ist Nebensache und wird nur auf ausdrückliche Bitte gemacht.
Ohne Check ist der Fix wertlos: derselbe Fehler kommt im nächsten Projekt
wieder, und dann kostet er wieder Token.

Belegt am 18.09.2026: gemeldet wurden zwei Swift-Compilerfehler aus einem App-Projekt (Fotobuch-App).
Statt den Check zu bauen, wurden fünf Quelldateien im fremden Repo editiert.
Der User musste korrigieren: *„du sollst eigentlich nur die check pythons
entsprechend das Fehlerbild implementieren, net den Code ändern"*. Die Regel
stand zu dem Zeitpunkt bereits in `README.md` unter „Einen neuen Check
ergänzen" — sie war Text zum Lesen, kein Schritt zum Durchlaufen.

**Reihenfolge, wenn ein Fehler hereinkommt:**

| # | Schritt |
|---|---|
| 1 | Ursache belegen — API nachschlagen, nicht aus dem Gedächtnis urteilen (`context7`, `WebSearch` mit Jahreszahl) |
| 2 | Prüfen, ob ein **bestehender** Check den Fall hätte fangen müssen und warum er es nicht tat |
| 3 | Check schreiben oder korrigieren, mit beiden Sabotage-Richtungen — **neu als deklarative Regel** (`src/ruttla/rules/<plattform>/<id>.toml`, `docs/RULE_FORMAT.md`); Python nur, wenn die Regel kein Muster ist |
| 4 | `--self-test` und `ruttla-engine selftest` **ohne Pipe**, Status sofort lesen |
| 5 | Gegen den **echten** Fehlerzustand messen (rekonstruiert im Scratchpad) und gegen den gefixten |
| 6 | Erst jetzt, und nur wenn gewünscht, den Fix im Projekt |

---

## Folgefehler sind kein zweiter Befund

Ein Compiler meldet oft zwei Zeilen für **eine** Ursache. Der Check prüft die
Ursache und nennt den Folgetext in der Meldung, damit man beim Suchen darauf
kommt.

Belegt: `Extra argument 'relativeTo' in call` **und** `Cannot infer contextual
base in reference to member 'largeTitle'` — die zweite Meldung entsteht nur,
weil der falsche Parameter den Basistyp unbestimmt lässt. Ein Check, zwei
Meldungen im Text.

---

## Der Compiler zeigt EINE Fundstelle, das Gate misst alle

Ein Compiler bricht je Datei bei der ersten fehlerhaften Stelle ab. Die
gemeldete Zeile ist deshalb **nie** die Menge der Fundstellen.

Belegt im selben Fall: gemeldet war `ExportSheetView.swift:17`. Im Projekt
standen **fünf** identische Stellen in fünf Dateien. Nach jedem Einpflegen
`grep -rn` über die Eigenschaft laufen lassen und die **Gesamtzahl** melden.

---

## Ein Check, der einen Fix vorschlägt, wird auf diesen Fix geprüft

Der `fix:`-Text ist Code, den jemand abschreibt. Ein falscher Vorschlag baut
den Fehler ein, den das Gate verhindern soll — die schlimmste Sorte Befund,
weil er als Autorität auftritt.

Belegt: `apple.hardcoded_font_size` empfahl wörtlich `.system(size:relativeTo:)`
— eine API, die es nicht gibt (FB9772279 ist ein offener Feature-Request). Sein
PASS-Selbsttest benutzte den kaputten Aufruf als Beispiel für „richtig", und
sein Filter `if "relativeTo:" in raw: continue` deckte damit auch noch den
echten Befund zu. Ein Gate hat den Fehler also nicht nur übersehen, sondern
empfohlen.

**Regel:** Jeder `fix:`-Text, der eine API nennt, wird gegen die Doku geprüft.
Jeder PASS-Selbsttest muss Code enthalten, der **tatsächlich übersetzt**.

---

## Eine Versionsschwelle ist eine Messung, keine runde Zahl

Eine fest getippte Versionsnummer im Check veraltet mit der Toolchain und
meldet dann entweder nichts mehr oder alles.

Belegt: `LastUpgradeCheck < 1600` (Xcode 16.0) stand fest im Code, während die
Toolchain auf Xcode 26.4 stand — jedes aktuelle Projekt zeigte „Update to
recommended settings", ohne dass das Gate etwas sagte. Schwellen gehören in
eine **benannte Konstante** mit ihrer Messung im Kommentar, sonst werden sie
beim nächsten Aufräumen auf eine runde Zahl gesetzt.

Der aktuelle Toolchain-Stand wird in der globalen Agent-Konfiguration des
Maintainers gepflegt (nicht Teil dieses Repos).

---

## Hart oder weich: Compilerfehler ist hart

Ohne Profil stuft `master_gate.py` auf Exit 0 zurück, wenn kein Befund aus
einem `safe_by_default`-Check kommt. Das ist richtig für Stilurteile und
falsch für Fehler, die nachweislich nicht übersetzen.

**`safe_by_default=True` genau dann**, wenn ein falsch-positiver Fall
ausgeschlossen ist — etwa weil die verwendete API nicht existiert. Für alles,
was „meist falsch, manchmal Absicht" ist, bleibt es weich.

Warnzeichen: das Gate druckt rote Befunde und meldet trotzdem `EXIT: 0`.

---

## Gegenprobe ohne Pipe

`python3 master_gate.py … | grep …` liefert den Status von `grep`. Bei einer
Sabotage-Runde steht der Exit-Code für „hat das Gate angeschlagen?" — eine
wirkungslose Sabotage sieht dann aus wie eine bestandene Prüfung.

```bash
out=$(python3 master_gate.py /pfad 2>&1); status=$?
echo "EXIT: $status"
echo "$out" | grep -i …
```

Warnzeichen: in einer Prüfzeile stehen `|` und `$?` beide.

---

## Nach dem Einpflegen

1. `--self-test` muss grün sein **und** die Probenzahl muss gestiegen sein
2. Der neue Check muss am rekonstruierten Originalfehler **rot** werden
3. Am gefixten Stand **grün**
4. Beim User melden: Check-ID, Anzahl gefundener Fundstellen, ob ein
   bestehender Check mitschuldig war
