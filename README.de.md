<p align="center">
  <img src="docs/icon/logo.svg" alt="Ruttla Logo" width="140">
</p>

# Ruttla — deutsche Dokumentation

**1. Öffentliches Repository-Gate (CI-geprüfte Vollscans dieses Repos, Branch [`ruttla-stats`](https://github.com/hehljo/Ruttla/tree/ruttla-stats)):**

[![Ruttla Repo Gate](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/hehljo/Ruttla/ruttla-stats/badge.json)](https://github.com/hehljo/Ruttla/tree/ruttla-stats)
[![Ruttla Repo History](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/hehljo/Ruttla/ruttla-stats/badge-history.json)](https://github.com/hehljo/Ruttla/tree/ruttla-stats)

**2. Maintainer-Dogfooding-Bilanz (aggregierte lokale [`ruttla stats`](docs/stats/ruttla-stats.md) über 18 private & öffentliche Projekte — Web, Godot, iOS/macOS, Python):**

[![Ruttla Dogfooding Stats](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/hehljo/Ruttla/main/docs/stats/ruttla-stats-badge.json)](docs/stats/ruttla-stats.md)

> Englische Hauptdokumentation: [README.md](README.md). Verträge (Exit-Codes,
> JSON, SARIF) sind in [docs/CONTRACTS.md](docs/CONTRACTS.md) verbindlich.
> `python3 master_gate.py` ist identisch mit dem Befehl `ruttla`.

**Ruttla** kommt von „rütteln“.

Ein normaler Linter liest den Code, wie er daliegt. Ruttla rüttelt daran, bis
herausfällt, was locker sitzt — genau das zeigt das Logo: zwei geschüttelte
Klammern, aus denen ein Käfer purzelt.

*Code → Ruttla rüttelt → was locker sitzt, fällt heraus.*

Es prüft nicht nur, ob eine Regel grün wird, sondern versucht aktiv, sie mit
einer Gegenprobe zum Scheitern zu bringen. Wenn nichts gemessen wurde, behauptet
Ruttla auch nicht einfach, alles sei in Ordnung.

Universelles, **tokenfreies** Quality Gate. Prüft ein Projekt lokal gegen die
destillierten Architektur- und Qualitätsregeln — ohne LLM, ohne Netz, in
Sekunden. Gedacht als Schritt **nach jedem Arbeitsblock**, in jeder CLI.

<!-- ruttla:version:begin -->
> Versionslinie: 0.1.0.
<!-- ruttla:version:end -->

## Entwickelt für Coding-Agents & KIs

Coding-Agents (Claude Code, Cursor, OpenAI Codex, GitHub Copilot, Aider, Windsurf) verbrennen tausende Token in Korrekturschleifen, wenn sie auf subtile Fallen stoßen. Ruttla liefert:

- **Token-dichte Agent-Ausgabe (`--format agent`)**: Genau eine tabgetrennte Zeile je Befund mit Datei, Zeile, Schweregrad und einem fertigen, belegten Fix (`FIX: ...`).
- **Null Token-Verbrauch**: Scans laufen offline und deterministisch; Netz gibt’s nur, wenn du es ausdrücklich startest: `ruttla update`, ein `ruttla hub`-Befehl, der lädt, oder ein Scan mit `--allow-network`.
- **Agenten-Einrichtung zum Kopieren**: [docs/AGENT_SETUP.md](docs/AGENT_SETUP.md) ist ein Prompt für jeden Coding-Agent — installieren, Gate am Ende jeder Aufgabe, gemeldeten Fehler als Projektregel einpflegen, und was nie ungefragt passiert.
- **Echte CLI-Verträge**: Unterscheidet glasklar zwischen fehlerfrei (`0`), blockierenden Fehlern (`1`), ungemessenen Checks (`2`) und Laufzeitfehlern (`3`). Kein falsches Grün bei fehlenden Tests.

## 🔴 Fehler kommt herein → Check bauen, nicht Code fixen

Wer einen Build-/Compiler-/Laufzeitfehler aus einem Projekt hierher meldet,
will einen **Check** — nicht eine Reparatur im fremden Repo. Der Fix dort ist
Nebensache und passiert nur auf ausdrückliche Bitte.

Ablauf und die belegten Fallstricke: **`CLAUDE.md`** in diesem Ordner. Die
Kurzfassung:

1. Ursache belegen (Doku, nicht Gedächtnis) — 2. prüfen, ob ein bestehender
Check versagt hat — 3. Check mit **beiden** Sabotage-Richtungen — 4.
`--self-test` ohne Pipe — 5. gegen den echten Fehlerzustand messen.

## Warum

Eine Regel ohne Gate ist nur ein Vorsatz. Die Guidelines standen als Text da
und verhinderten trotzdem nichts, weil Text zum Lesen kein Schritt zum
Durchlaufen ist. Dieses Paket macht die maschinell prüfbaren davon ausführbar.

## Installation

```bash
curl -fsSL https://raw.githubusercontent.com/hehljo/Ruttla/main/install.sh | sh   # Linux, macOS
```

Windows (PowerShell): `irm https://raw.githubusercontent.com/hehljo/Ruttla/main/install.ps1 | iex`.
Das Skript legt eine eigene Python-Umgebung an (Python ≥ 3.11 nötig).
Es prüft das Release-Manifest gegen `SHA256SUMS` und installiert das Paket
vom dort genannten Commit. Danach prüft `ruttla update` im selben Kanal
die Prüfsumme der passenden Rust-Engine und installiert sie.

Lokal im geklonten Repository:
```bash
python -m pip install -e .
```

## Update

`ruttla update` installiert Paket und passende Engine aus dem letzten GitHub-Release in die aktive Python-Umgebung — beide aus demselben Commit, die Engine geprüft gegen `SHA256SUMS`. Ohne getaggtes Release nimmt es `nightly`, gebaut aus dem letzten grünen CI-Lauf auf `main` (`--channel stable|nightly` wählt fest). Der ausdrücklich gestartete Befehl nutzt pip und braucht Netz; normale Scans bleiben offline. Ein lokaler Quellcode-Klon wird dabei nicht verändert.

Bei einer editierbaren Installation (`pip install -e .`) stattdessen den Klon mit `git pull` aktualisieren.

## Ein Befehl, Erkennung inklusive

`ruttla .` braucht keine Konfiguration. Die Plattformen werden an
Markerdateien erkannt (`src/ruttla/platforms.toml`, z. B. `*.xcodeproj`,
`package.json`, `project.godot`, `*.csproj`), und zwar **je Teilprojekt**: In
einem Monorepo bekommt eine iOS-App in `ios/` und eine Web-App in `web/` je ihr
eigenes Regelpaket, und keine Regel sieht die Dateien eines Teilprojekts einer
anderen Plattform. Plattformen ohne Regelpaket stehen im Bericht
(`platforms_without_pack`), statt still als bestanden durchzugehen.
`[project] platform` in `.ruttla.toml` schaltet ein Paket zusätzlich ein.

## Regel-Engine (Rust)

Neue Regeln sind Daten: eine TOML-Datei je Regel unter `src/ruttla/rules/`
([docs/RULE_FORMAT.md](docs/RULE_FORMAT.md)), ausgeführt von `ruttla-engine`
(Rust, linearzeitige `regex`-Crate, Dateien parallel). Regeln, die parsen
oder Zustand über mehrere Dateien brauchen, bleiben Python-Checks.

Installationsskript und `ruttla update` legen eine fertige Engine neben das
`ruttla`-Skript (Linux x86_64/arm64, macOS arm64/x86_64, Windows x86_64). Ohne
Engine melden die deklarativen Regeln *nicht gemessen*, nie grün. Auf anderen
Plattformen selbst bauen (Rust ≥ 1.85):

```bash
cargo build --release --locked --manifest-path engine/Cargo.toml
export RUTTLA_ENGINE_BIN="$PWD/engine/target/release/ruttla-engine"   # für eine pip-Installation anderswo
```

`ruttla rule test PFAD` prüft eine Regel oder ein Regelpaket vor dem Merge
oder Teilen: isoliert geladen, Fixtures, ungeprüfte Ausschlüsse, ID-Kollision
und Laufzeitbudget ([docs/RULE_FORMAT.md](docs/RULE_FORMAT.md)).

Ein Checkout findet sein eigenes Build ohne Variable. Auf `PATH` oder im
geprüften Ordner wird die Engine nie gesucht. `--engine required` macht eine
fehlende Engine zum Runner-Fehler (Exit 3) — so gehört es in die CI. Eine Engine
mit anderer Hauptversion als das Paket wird immer mit Exit 3 abgelehnt.

## Aufruf

```bash
ruttla /pfad/zum/projekt                              # Textbericht
ruttla . --format agent                               # eine Zeile je Befund (für KIs/Scripts)
ruttla . --format json                                # vollständiger Report
ruttla . --json report.json                           # Report in eine Datei
ruttla . --sarif ruttla.sarif                         # SARIF 2.1.0 für CI
ruttla . --changed-only origin/main                   # nur Geändertes
ruttla . --platform apple                             # nur eine Plattform
ruttla . --check 'secrets.*'                          # nur diese Checks
ruttla --list                                         # alle Checks zeigen
ruttla --list --format json                           # Katalog als JSON (oder --format markdown)
ruttla --explain secrets.hardcoded_credential         # Doku & Begründung der Regel
ruttla --self-test                                    # Sabotage-Gegenprobe
```

Ohne Installation direkt aus dem Checkout: `python3 master_gate.py …` (identisch).

## Exit-Codes — der Vertrag mit der aufrufenden CLI

| Code | Bedeutung |
|---|---|
| `0` | grün: bestanden, soweit hier messbar |
| `1` | mindestens ein **blockierender** Befund |
| `2` | **nicht gemessen** — kein Check konnte laufen. Kein Erfolg. |
| `3` | Gate-Absturz oder Fehlbedienung |

Code `2` ist der Kern: „null Checks gelaufen" ist rot, nicht grün. Wer nur auf
`!= 0` prüft, verbucht einen Abbruch als Erfolg.

## Für eine KI als Aufrufer

`--format agent` gibt tabgetrennte Zeilen mit stabilen IDs aus:

```
VERDICT=failed EXIT=1 PASS=13 FAIL=15 UNMEASURED=12 ERRORS=7 WARNINGS=66
ERROR	godot.add_child_before_configure	zone.gd:158	…	FIX: …
UNMEASURED	apple.bundle_id_mismatch	Kein .xcodeproj gefunden.
NEXT_ACTION	Die Befunde mit severity=error beheben. …
```

`--format json` liefert zusätzlich `next_action`, `platforms_detected`,
`units_examined` je Check und den Grund jedes `unmeasured`. Angeknüpft wird an
`check_id` — nie an einen Anzeigetext, der sich beim nächsten Wording-Fix ändert.

**Wichtig beim Aufruf aus einem Skript:** Ausgabe in eine Variable, Status
sofort danach lesen, **dann** erst filtern. `gate.py | head -3` liefert immer
die 0 von `head`.

```bash
out=$(python3 master_gate.py . --format agent); status=$?
echo "$out" | head -20
```

## Profil: `.ruttla.toml` (alt: `.qualitygate.toml`) — Ausschlüsse und Schärfe je Projekt

Die Datei kommt ins **Wurzelverzeichnis des geprüften Projekts** (nicht hierher).
Sie regelt zwei Dinge: **was gar nicht erst gelesen wird** und **wie scharf**
ein Befund zählt.

Ohne Profil laufen nur die universell sicheren Checks hart — ein Gate, das im
fremden Projekt sofort rot wird über Dinge, die funktionieren, verliert das
Vertrauen, mit dem es durchgesetzt wird. Mit Profil entscheidet das Projekt:

```toml
config_version = 1

[gate]
strict = false
exclude = ["legacy/**", "vendor/**"]

[brand]
names   = ["Acme"]                  # sonst aus package.json abgeleitet
sources = ["src/brand.ts", "src/i18n/*"] # hier GEHÖRT der Name hin

[severity]
"secrets.*"                  = "error"
"i18n.literal_in_markup"     = "warning"
"godot.untyped_declaration"  = "off"
```

### Dateien und Ordner ausschließen

| Schlüssel | Matcht | Wirkung |
|---|---|---|
| `exclude` | den **relativen Pfad** per Glob (`fnmatch`) | Datei wird übersprungen. `"extracted/**"`, `"**/*.generated.ts"`, `"legacy/**"` |
| `exclude_dirs` | den **Verzeichnisnamen** allein, auf jeder Ebene | ganzer Ast wird beim Durchlaufen abgeschnitten — schneller bei großen Bäumen |

Pfade mit Leerzeichen brauchen keine Sonderbehandlung: `"extracted/**"` fängt
auch `extracted/Some Vendor/web/index.html`.

Eine Reihe Ordner ist **immer** ausgeschlossen, ohne Profil: `node_modules`,
`.git`, `build`, `dist`, `DerivedData`, `Pods`, `.godot`, `vendor`, `venv`,
`__pycache__` und weitere (`DEFAULT_EXCLUDE_DIRS` in `src/ruttla/discovery.py`).

> **Git-Ignore gilt mit:** Unversionierte Dateien, die Git ignoriert, prüft
> Ruttla nicht. Versionierte Dateien prüft es immer, auch wenn ein Muster auf sie
> passt. Ohne Git-Arbeitsbaum entfällt das; der Report sagt, ob Git-Ignore
> angewendet wurde.

**Warum das kein Schönheitsthema ist:** Belegt am 18.09.2026 (Fotobuch-App) —
ein Lauf meldete **5825 Befunde**, davon **5812 (99,8 %)** aus `extracted/`,
einem 754 MB großen entpackten Fremdarchiv mit fremdem Marketing-HTML. Übrig
blieben **13** echte, alle auf INFO-Ebene. Ein Check, der tausendfach über
fremdes Material meldet, deckt die echten Befunde zu — ein grüner Lauf mit
Tausenden Warnungen ist kein grüner Lauf.

Gegenprobe nach jedem neuen Ausschluss, **beide Richtungen**: Fällt die Zahl
für das ausgeschlossene Verzeichnis auf null, **und** bleibt eine bekannte
Fundstelle außerhalb weiterhin gemeldet? Sonst ist aus dem Ausschluss eine
stille Freistellung geworden.

```bash
out=$(python3 master_gate.py /pfad --format agent --max-findings 9999); status=$?
echo "$out" | grep -E '^(ERROR|WARNING|INFO)' | awk -F'\t' '{print $1"\t"$2}' \
  | sort | uniq -c | sort -rn      # welcher Check macht die Masse?
```

## Akzeptierte Befunde und Agenten-Fixes

Ein Befund, der bewusst bleibt, steht in `.ruttla/baseline.toml`: je
Fingerabdruck ein Eintrag mit Anzahl, Grund und Ablaufdatum (höchstens ein
Jahr). `ruttla baseline create --reason … --expires JJJJ-MM-TT` nimmt beim
Einführen einmal die heutigen Befunde auf, danach kommt jeder Eintrag einzeln
dazu (`ruttla baseline add --check ID --file PFAD …`). Abgelaufene Einträge
unterdrücken nichts mehr, Einträge ohne Befund werden gemeldet;
`ruttla baseline show` listet sie.

`--trusted-ref REF` liest Profil und Ausnahmen aus REF (z. B. `origin/main`)
statt aus dem Arbeitsbaum — ein Branch kann damit weder eine Regel abschalten
noch seinen eigenen Befund akzeptieren. `ruttla guard --base REF` endet mit 1,
wenn eine Änderung die Prüf-Policy anfasst (Profil, `.ruttla/`, Workflows,
CODEOWNERS, `.gitignore`), Unterdrückungs-Kommentare hinzufügt oder Tests
entfernt — die Abnahme für automatische Fixes. `ruttla triage REPORT.json …
--out ORDNER` macht aus JSON-Reports Fix-Aufträge je Repo und Fix-Klasse
(mechanical, catalog, judgement, security; Tabelle
`src/ruttla/fix_classes.toml`, nicht gelistete Regeln sind judgement). Ein
gemeinsamer CI-Workflow für viele Repos steht in
`docs/integrations/github-actions.md`.

## Die drei Ausgänge

Jeder Check meldet `pass`, `fail` **oder** `unmeasured` mit Begründung. Ein
Check, der seine Eingabe nicht herstellen konnte, meldet nie still grün —
„grün, soweit hier messbar" ist die ehrliche Aussage, und der Report sagt
dazu, welcher Teil dadurch **nicht** gemessen ist.

## Selbstgegenprobe

```bash
python3 master_gate.py --self-test
```

Jeder Check trägt mindestens zwei Proben: eine mit absichtlich kaputten Daten
(muss `fail` liefern) und eine mit gesunden (muss `pass` liefern). Nur kaputte
Daten zu testen zeigt, dass ein Gate rot werden *kann* — nicht, dass es bei
gesunden Daten grün bleibt. Ein falsch-positives Gate ist schlimmer als keins.

Der Lauf meldet außerdem, welche Checks **keine** Probe haben. Die sind
ungeprüfte Zusagen.

## Einen neuen Check ergänzen

Ein Build-Fehler, der einmal aufgetreten ist, gehört ab dann tokenfrei
abgefangen — das ist der Zweck dieses Repos, siehe `CLAUDE.md`.

**Zuerst als deklarative Regel:** eine TOML-Datei
`src/ruttla/rules/<plattform>/<id>.toml` mit Muster, Meldung und mindestens
einer `fail`- und einer `pass`-Fixture — Aufbau, Zeilenmodus (`per_line`) und
Port-Ablauf in [docs/RULE_FORMAT.md](docs/RULE_FORMAT.md). Prüfen mit
`engine/target/release/ruttla-engine selftest --rules src/ruttla/rules --rule ID`.

**Nur wenn die Regel kein Muster ist** (Parsen, Zustand über mehrere Dateien,
Lookaround) als Python-Check in `src/ruttla/checks/<plattform>/`:

```python
@register(
    "apple.mein_check",              # stabile ID = der Vertrag
    "Kurzbeschreibung",
    platform="apple",
    severity=Severity.ERROR,
    guideline="IOS_DEBUGGING_GUIDELINES.md § …",
    self_tests=[
        SelfTestCase(name="kaputt", files={...}, expect=Status.FAIL),
        SelfTestCase(name="gesund", files={...}, expect=Status.PASS),
    ],
)
def check_mein_check(ctx: Context) -> CheckResult:
    """Warum es diese Regel gibt — mit dem belegten Fall."""
    ...
```

Das Modul wird automatisch geladen: der Runner iteriert über `checks/`, statt
eine Liste zu pflegen — eine gepflegte Liste ist die zweite Liste. Und er
wertet „null Module geladen" ausdrücklich als Fehler.

**Regeln für einen neuen Check:**

1. Miss die **Eigenschaft**, nicht die Bauform, die sie gerade liefert. Ein
   Gate, das einen konkreten Typ verlangt, verbietet die bessere Lösung.
2. Der Prüfgegenstand ist der **Kandidat**, nicht der Verstoß. Wer nur die
   Treffer zählt, meldet im gesunden Projekt `unmeasured` statt `pass`.
3. Kein Anzeigetext als Anker — gegen Bezeichner ankern.
4. Beide Richtungen als Sabotage-Probe, sonst ist der Check nicht fertig.
5. Der `fix:`-Text ist Code, den jemand abschreibt — jede darin genannte API
   gegen die Doku prüfen. Ein Check, der eine nicht existente API empfiehlt,
   baut den Fehler ein, den er verhindern soll (belegt: `hardcoded_font_size`
   empfahl `.system(size:relativeTo:)`).
6. Versionsschwellen als benannte Konstante mit ihrer Messung im Kommentar,
   nie als getippte Zahl im Vergleich.
7. `safe_by_default=True` nur, wenn ein falsch-positiver Fall ausgeschlossen
   ist — etwa weil die verwendete API nicht existiert. Die Begründung gehört in
   `docs/audits/hard-rules.tsv` (Test: `tests/test_hard_rules.py`).

## Apple: Store-Pflichtangaben im App-Target

Fünf Checks aus einem einzigen belegten Upload nach App Store Connect
(reale macOS-App, Bundle-ID anonymisiert, 2026-09-22). Alle fünf Fehler bauen lokal
fehlerfrei durch und fallen erst bei Apple auf:

- `apple.release.app_category_missing` — kein `LSApplicationCategoryType`
  (Pflicht im Mac App Store; ohne Profil nur Hinweis)
- `apple.release.app_sandbox_missing` — `com.apple.security.app-sandbox`
  fehlt oder steht auf `false` (App Review verlangt sie für jede
  Mac-App-Store-App; ohne Profil nur Hinweis)
- `apple.release.signing_team_missing` — `DEVELOPMENT_TEAM` fehlt oder ist
  leer **im App-Target**
- `apple.release.display_name_missing` — kein `CFBundleDisplayName`
- `apple.release.xcstrings_incomplete` — String Catalog mit unübersetzten
  Schlüsseln

**Warum der Prüfbereich das Target ist, nicht die Datei.** Der bestehende
Check `apple.project_settings` sucht `DEVELOPMENT_TEAM` mit einem
dateiweiten `re.search`. Bei der macOS-App blieb er dadurch grün, obwohl das
App-Target kein Team trug: irgendein anderes Objekt in der `project.pbxproj`
enthielt den Schlüssel. Die neuen Checks lösen deshalb
`PBXNativeTarget` → `XCConfigurationList` → `XCBuildConfiguration` auf und
messen jede App-Konfiguration einzeln. Gefiltert wird über
`productType == com.apple.product-type.application`, also die **Eigenschaft**
„ist eine Anwendung" — Testbundles, Helper und Extensions brauchen diese
Angaben nicht.

**Die Plattformerkennung war die eigentliche Falle.** Zwei Fehlversuche, beide
am echten Projekt gefunden:

| Erste Fassung | Warum sie falsch war |
|---|---|
| `SDKROOT` nur in der Target-Konfiguration lesen | Xcode legt es auf **Projektebene** ab. Die macOS-App galt dadurch als plattformlos, der Sandbox-Check meldete `UNMEASURED` statt des vorhandenen Fehlers |
| `MACOSX_DEPLOYMENT_TARGET` als Mac-Merkmal werten | Ein reines iOS-Projekt (`SDKROOT = iphoneos`) trägt es als Beiwerk von Mac Catalyst. Jede iOS-App hätte eine fehlende Mac-Sandbox gemeldet — ein falsch-positives **hartes** Gate |

Maßgeblich ist das SDK, gegen das gebaut wird. Gegengeprobt an vier realen
Projekten: die macOS-App rot, zwei iOS-Apps (eine davon final im App Store)
grün beziehungsweise ehrlich `UNMEASURED`.

**Ohne Profil sind diese Checks Hinweise.** Kategorie und Sandbox sind nur im Mac
App Store Pflicht; eine per Developer ID verteilte App braucht beides nicht. Welche
Regeln ohne Profil blockieren und warum, steht in `docs/audits/hard-rules.tsv`.

## Medien-Pipelines

`src/ruttla/checks/universal/media.py` fängt vier belegte Fehlerklassen statisch und ohne FFmpeg-,
GPU-, Netz- oder Modellstart ab:

- `media.ffmpeg_limiter_auto_level`: `alimiter` ohne abgeschaltetes Auto-Level
- `media.tts_without_duration_guard`: TTS gelangt ohne harte Dauerprüfung in Mix oder Mux
- `media.mux_without_stream_probe`: Output-Streams und Sprachmetadaten werden nach dem Mux nicht wirkungsgeprüft
- `media.powershell_text_argument_split`: dynamischer Freitext wird über `Start-Process -ArgumentList` zerlegt

Die Checks prüfen Quellcode und Orchestrierung. Peak, Streamreihenfolge,
Decodierbarkeit und Hörqualität des fertigen Artefakts bleiben zusätzliche
Ausgabeprüfungen; Existenz eines Filters ist nicht seine Wirkung.

## Python-Dienste

`src/ruttla/checks/python/services.py` — fünf Fehlerklassen aus einem Live-Trading-Bot
(23.09.2026), alle code-technisch vermeidbar:

- `python.apscheduler_misfire_default` (error): Scheduler ohne
  `misfire_grace_time` — Default 1 s, verspätete Jobs werden **verworfen**.
  Belegt: Stop-Loss-Check 255× übersprungen, Schwesterbots 177× / 119×.
- `python.telegram_token_log_leak` (error): Root-Logger auf INFO/DEBUG in
  einem Prozess mit Telegram-Client, ohne `httpx` (bzw. `urllib3` bei DEBUG)
  zu drosseln — die Request-URL enthält `/bot<TOKEN>/`. Geprüft wird die
  Datei, die Telegram tatsächlich ruft; Drosselung zählt im selben Projekt
  (nächstes `requirements.txt`/`pyproject.toml`).
- `python.yahoo_chart_last_bar_dropped` (error): Yahoo `v8/finance/chart`
  liefert die letzte Tageskerze (XETRA u. a.) mit `close=None`; `dropna`
  ohne Auffüllen aus `meta.regularMarketPrice` = Kurs von vorgestern.
- `python.http_retry_non_idempotent` (warning): Retry-Schleife wiederholt
  POST/PUT/beliebige Methode nach Timeout — mögliche Doppelorder.
- `python.hardcoded_fx_fallback` (warning): Wechselkursfunktion fällt still
  auf eine feste Zahl zurück (belegt: 1.05 griff monatelang, echt 1,146).

**Nicht statisch prüfbar, deshalb kein Gate:** ob ein Signal vor der Order
gegen einen Live-Kurs gehalten wird (Kurs-Schutz) und ob async-Jobs
synchron blockieren — beides steht als Regel in den Projektregeln des Dienstes und ist
im Projekt per Test abgesichert.
Dateirechte (`.env` weltlesbar) lassen sich im Selbsttest-Format nicht
herstellen — ebenfalls kein Gate.

## Lokale Statistik (Opt-in, Default aus)

`ruttla stats enable` erfasst Scans ab jetzt, nur auf diesem Rechner; vorher
nichts, übertragen wird nie etwas. Die SQLite-Datei liegt im
Benutzer-Datenverzeichnis (`$XDG_DATA_HOME/ruttla`, `~/Library/Application
Support/ruttla`, `%APPDATA%\ruttla`; abweichend per `RUTTLA_STATS_DIR`), nie im
geprüften Repo. Gespeichert: Zählwerte je Scan, Regel und Schwere, CI oder lokal
(Variable `CI`) und je Befund ein HMAC-Fingerabdruck über Regel, relativen Pfad
und normalisierte Evidenz mit lokalem Salt. Nie gespeichert: Quelltext, Evidenz,
Meldungen, Secrets, Klartextpfade, Repo-Namen — ein Projekt ist eine lokale
Zufalls-ID. *Behoben* heißt: der Scan hat die Stelle erneut geprüft (Regel lief
gemessen, Datei im Prüfbereich und vorhanden); sonst *unbestimmt*. Report,
Reporter und Exit sind mit und ohne Statistik gleich; ein Statistikfehler bricht
nie einen Scan. `ruttla stats [--period 7|30|90|all]` zeigt das Dashboard (oben die Bilanz über
alle Läufe: verschiedene gefundene Probleme, davon behoben, Regressionen, Läufe
mit blockierendem Befund — gezählt je Fingerabdruck, nicht je Scan),
`stats export` schreibt JSON, Markdown und ein shields.io-Badge-JSON (`ruttla-stats-badge.json`), `stats disable` stoppt und behält die
Daten, `stats delete --yes` löscht sie. Scans unterhalb des Temp-Verzeichnisses
(Testläufe, Wegwerf-Klone) werden nicht erfasst.
`ruttla . --lifecycle` hängt an den Textreport den Lebenszyklus dieses Scans —
neu · weiter vorhanden · wieder aufgetreten (Regression) · behoben · unbestimmt,
mit den Regeln hinter Regressionen, neuen und behobenen Befunden. Ohne Erfassung
steht dort *nicht gemessen*, nie „0 neu“; JSON, SARIF und Agent-Format bleiben
unverändert.

Für einen **öffentlichen** Nachweis schreibt `ruttla badge update` aus einem
Vollscan eine Karte: Badge für jetzt und für den Verlauf (shields.io),
`history.jsonl` und eine Übersichtsseite — nur Zählwerte und Regel-IDs, jede
Zeile an Commit, Ruttla-Version und CI-Lauf gebunden, Verlauf ab dem ersten
erfassten Scan. Opt-in je Repo über einen Workflow, der auf einen eigenen Branch
veröffentlicht: [docs/integrations/stats-badge.md](docs/integrations/stats-badge.md).
Die aggregierte lokale Dogfooding-Bilanz des Maintainers über private und
öffentliche Projekte liegt unter [docs/stats/ruttla-stats.md](docs/stats/ruttla-stats.md).

## Was das Gate NICHT kann

Statische Textanalyse sieht Positionen, keine Kollisionen und keine Kontraste.
Für Gerendertes (PDF, Canvas, Layout im Browser) bleibt die Messung an der
Ausgabe nötig (Browser- bzw. PDF-Rendermessung). Dieses Gate fängt die
Fälle ab, die schon in der Quelle sichtbar sind.

