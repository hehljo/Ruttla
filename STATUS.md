# STATUS

## Large workspace scans and README release lines (2026-12-27)

- Both READMEs derive the release line from the package version. The K2
  display-marker search passed across 26 files. The package and engine
  version check is scheduled in R6-1.
- The full 14,612-file scan produced a report in 172.75 s. The previous run
  reached the 175 s limit during brand matching. On the fixed comparison
  inventory, both versions reported the same 5,118 findings and measured units.
  The runtime-proof rule reported identical invalid inputs on both revisions.
- The performance measurements and regressions are recorded in
  [PERFORMANCE_BUDGET.md](docs/PERFORMANCE_BUDGET.md) and `tests/test_performance.py`.

## Web PWA/Asset checks, module split and baseline freeze (2026-11-20)

- Added warning `web.pwa_workbox_api_bypass` (detects `VitePWA` `workbox` configs without `/api/` `navigateFallbackDenylist` / `navigateFallback: null` and `NetworkOnly` runtime caching when frontend code calls `/api/`), with healthy, defect, comment-only and unmeasured probes.
- Extended `web.server_only_reaches_browser` to recognize `.json`, `.webp`, `.gif`, `.ico`, `.scss`, `.sass`, `.less`, `.woff` static imports without false `unknown` findings.
- Split `src/ruttla/checks/web/rules.py` below the 1,000-line module threshold (`pwa.py`, `layout.py`, `legal.py`; `rules.py` 605 lines) and regenerated `docs/RULES.md`.
- Updated `tests/golden/check_ids.txt`, `tests/golden/check_ids_removed.txt`, `tests/test_baseline.py`, and `tests/test_golden.py` to freeze and verify the full active rule registry independently of `legacy_projection.json`.

## Physical safe-area spacing ownership (2026-11-04)

- New warning `web.safe_area_margin_padding_doubled`, local CSS declaration scope.
- Narrowed ignored-artifact scanning for inert register/result/finding metadata
  and docstrings; executable calls and path aliases used for reads stay visible.
- Verification completed: 519 unit cases (516 passed, three existing optional
  skips), 998/998 self-test fixtures, current catalogue, strict self-scan
  19 PASS/35 UNMEASURED/zero findings, changed scan and real CSS source control.
- Evidence: `build/qa/safe-area-20261104T061710Z-c9b583fc/`. Initial strict scan
  exposed the metadata false positives; corrected and verified with isolated
  executable-read defects. No native runtime, bank login or app rebuild claimed.

## Aggregate proof writer advisory (2026-11-02)

- Added warning `quality.contract_proof_without_runner_writer`: explicit proof
  IDs are resolved from Python receipt calls and matched to shell/Python runner
  argv. No producer-name list, target execution or new hard default rule.
- Four self-test fixtures and 16 unit/CLI cases cover real/missing producers,
  no subject, aliases, lexical noise, dynamic commands, independent runners,
  nested scopes, config argv and assignment-versus-command parsing.
- Six template behavior tests cover per-run logs, summary/stdout, failures,
  Ruttla-last, empty/invalid config, space/metering failure, locks, unique runs
  and literal argument handling. Installed template is byte-matched to fixture.
- Full suite:513 tests,510 passed,three existing optional skips. Self-tests:
  965/965; Rust150/150. A subsequent strict scan found one multiline whitespace
  regex issue; narrowed to horizontal whitespace and targeted revalidation.
- Full evidence: `build/qa/proof-runner-20261102-083135-952422/`.
  Final targeted evidence and clean source gates are recorded in the task report.
- Public scope/limits and repeatable verification: `docs/PROOF_RUNNER.md`.
  Missing/unsupported runners remain UNMEASURED; no runtime/device approval.

## Derived runtime proof sources (2026-11-01)

- Version-1 proof inputs now support `source_globs`, `exclude_globs` and explicit
  `include_ignored_globs`; exact `sources` and existing receipt formats remain
  supported. Membership is derived afresh from local Git, sorted and deduplicated.
- Missing exact inputs, unavailable inventories and empty selections have an
  actionable invalid-input outcome (ERROR/exit 3); stale receipts stay FAIL/1.
  No target execution, network calls or speculative sibling-scope warnings.
- Tests cover healthy old/new formats, additions, tracked deletion, ignored
  artifacts, exclusions, nested roots, path safety and input-error CLI output.
- Validation: full suite 491 tests,488 passed,three existing optional skips;
  self-tests961/961; generated catalogue current; strict scan18 PASS,
  34 UNMEASURED,zero findings. Source-only migration comparison preserves every
  existing input across seven proofs; all seven snapshots load without errors.

## Godot scroll gesture coverage (2026-11-01)

- Added advisory `godot.scroll_without_drag_probe`, scoped to the nearest
  `project.godot`: count static/dynamic scroll-list candidates, require a
  source call to a drag probe, and keep absent subjects unmeasured.
- Twelve healthy/defect/unknown fixtures and nine CLI regression tests cover
  programmatic-only scrolling, probe installation without use, lexical noise,
  custom button inheritance, scene ancestry and cross-project isolation.
- Full suite:474 tests,471 passed,three optional skips. Self-tests:961/961;
  engine self-tests:150/150. Catalogue current; strict self-scan:18 PASS,
  34 UNMEASURED,zero findings. Rust engine built offline for these gates.
- Real current/HEAD controls distinguish application probe calls correctly.
  Custom gesture names and nested Godot projects remain explicit advisory
  review boundaries; source presence is no runtime/device proof. No commit/push.

## Uncommitted batch reviewed and repaired (2026-10-30)

- The 2026-10-18 narrowing of `web.loading_without_null_state` was missing from
  the working tree (test and fixture present, check unchanged since 2026-09-24).
  Re-implemented from the test contract: only explicit `boolean | null` states
  with literal initializers are measured; UI booleans stay unmeasured.
- Public guideline mappings added for eight rules (six already unmapped on
  HEAD, two new SQL migration rules); docs/RULES.md regenerated.
- Booking/payment/SMS checks moved from `checks/web/rules.py` (1158 lines) to
  `checks/web/booking.py`; rule IDs and probes unchanged.
- Gates: unit suite 376 tests OK (three optional skips), self-tests 945/945,
  engine selftest 150/150, docs current, strict self-scan 18 PASS/34 UNMEASURED,
  zero findings. Not committed.

## Finalized ZIP and service-readiness lessons (2026-10-26)

- Added advisory `python.zip_crc_before_writer_closed` for direct CRC checks
  inside imported ZipFile writers with literal w/a/x modes. It reads source AST
  only; rebinding, dynamic modes and deferred callbacks remain unmeasured.
- A real Windows packaging failure disappeared after closing and reopening
  the same intact ZIP. Healthy read contexts precede each isolated writer-mode
  mutation; shadows and unrelated constructors are covered separately.
- Guidance separates exact-byte preset restoration, Godot editor/extended CLI
  support, account-token verification, honest HTTP application identifiers and
  source/instance-bound readiness notifications. No speculative live-state rule.
- Four focused tests pass; self-tests 942/942 (baseline933/933), generated
  catalogue current, strict full and changed self-scans:18 PASS/34 UNMEASURED,
  zero findings. The real corrected packager is green; the original writer
  defect fails a separate strict CLI probe.
- Full unit suite:376 tests,17 failures,three optional skips. No archive test
  failed. Nine existing web/monolith failures were reproduced in an isolated
  copy without the new check/tests/mapping; eight missing public mappings are
  unchanged with/without the new catalogue family. These unrelated conditions
  remain open; no complete-suite success, commit or publication is claimed.
- Existing edits preserved. External download, token, boot and native runtime
  observations remain guidance and explicit integration gates.

## Local Swift package prerequisites (2026-10-22)

- Added advisory `apple.swift_package_local_dependency_missing` for direct
  literal local dependencies whose Package.swift is absent before resolution.
- Healthy installed packages precede missing-directory/manifest controls;
  dynamic/interpolated/external paths and source examples remain unmeasured.
- No repository access, target-code execution or native-build claim.


## Web state scope and runtime behavior evidence (2026-10-18)

- Narrowed `web.loading_without_null_state` to explicit nullable-boolean literal
  initializers. UI/activity booleans, aliases and dynamic initializers are not
  assigned business meaning from their names; unsupported scope is unmeasured.
  The remaining info advisory allows intentionally known/cached initial results.
- Public guidance separates local locks from server authentication, awaited
  persistence from UI closure, and startup failures from background refresh.
  Existing source-bound proof contracts cover those behaviors without launching
  target code from the scanner or adding speculative authentication regexes.
- A separate reference app now records eight API and 22 Chromium cases through
  its explicit quality runner. Previous proof is invalidated before retrying.
  Healthy execution preceded five isolated runtime defects; all failed as
  intended. Fourteen isolated receipt defects were rejected; restored proof passed.
- Rule scope has four additional unit/CLI tests and 11 self-test controls.
  Full suite: 322 tests, 319 passed and three optional skips. Self-tests: 845/845.
  Full/changed self-scans: 17 PASS, 28 UNMEASURED, no findings. Generated catalogue
  and whitespace checks passed. Catalogue generation also includes an already
  registered path-normalization rule missing from the previous generated file.
  No new rule ID, target execution during scans, commit or push.

## Explicit XCFramework architecture inspection (2026-10-13)

- Added an explicit offline companion tool and operation guide. It compares
  inventoried Mach-O/fat/archive CPU slices with XCFramework metadata; ordinary
  scan exclusions and byte limits remain effective. This is not a registered
  default rule, native execution or a build/boot receipt.
- Actual healthy simulator archive passed before an isolated metadata defect
  failed; the originally observed absent-CPU mismatch was detected too.
- Six binary/coverage/path tests passed; existing self-tests 787/787 passed.
  Strict self-scan and changed scan: 16 PASS, 28 UNMEASURED, no findings.
- Full suite: 318 tests, 314 passed, three skipped, one provenance failure in
  existing foreign rule/catalogue edits. Those files were not changed here.
  Generated rule catalogue check passed. No commit or push.

## Authenticated integration and storage guidance (2026-10-10)

- Documented production-client Realtime events with foreign positive controls,
  account-switch cache isolation, independent persisted UI results, and isolated
  native repository/queue replay versus process restart/full sync/device proof.
- Recorded canonical inventory freeze, global contract invalidation, recovered
  remote-worker failures, secret-safe fixture transport, and destination-space
  checks with measured category sizes and explicitly authorized cache retention.
- Android compile/lint, `NO-SOURCE`, literal-percent generation and real compiler
  controls remain separate from emulator/device acceptance.
- Guidance only; existing runtime-proof check covers source freshness/named cases.
  No new rule, receipt exemption, target execution, commit or push. Existing local
  code changes are preserved. Changed scan: 16 PASS, 28 UNMEASURED, no findings.
  Generated rule catalogue refreshed and its check passed; diff whitespace clean.

## Local database runner evidence (2026-10-09)

- Independent Astra review found destructive container reuse, public test-port
  binding and swallowed empty/failed SQL sections in Vylea's existing runner.
- Project fixes require fresh containers, loopback, bounded own cleanup, positive
  complete named sections, client/parser exits and exact historical SQL errors.
  Healthy/defect controls and an isolated 87-check PostgreSQL run passed.
- Source triage distinguishes keychain identifiers/PEM-marker regex false
  positives from a real hardcoded API auth comparison. Ignored local credentials
  require actual Git verification; this scanner's ignore helper is conservative.
  No credential values are documented and no rotation/deployment inferred.
- Documentation only here; existing rules and edits preserved. User explicitly
  leaves all Ruttla changes uncommitted and unpushed. No HTTP/native acceptance.

## Simulator environment evidence (2026-10-09)

- Public guidance distinguishes SSH/device-list readiness from an actual bounded
  simulator boot, records host/session symptoms without claiming a root cause,
  and requires explicit authorization for shared-service restarts.
- Cleanup diagnostics preserve the primary error and remain separate from test
  success. Local runner controls do not establish remote OS responsiveness.
- Terminal migration failure with exit zero is now documented. Project runtime
  contracts require named boot-complete cases; healthy and isolated defective
  output probes reject false success. No global host-cause heuristic was added.
- Actual app UI additionally requires complete resources, real test targets and
  device-bound screenshot attachments. Final scans wait for stable receipts; a
  concurrent receipt replacement invalidated an intermediate input snapshot.
- Documentation only: no new check, runtime execution, native-evidence exemption,
  commit or push. Existing rule/code changes remain untouched.

## Native test project and technical-string scopes (2026-10-09)

- Fixed false positives for machine identifiers containing the configured brand,
  duplicate case variants of that brand, and parseable Python bootstrap snippets.
  Explicit UI literals still produce findings, including multiline sinks; this is
  bounded source analysis, not runtime data-flow proof.
- Pure XCTest schemes may omit ArchiveAction only when real referenced test
  targets, testing-enabled/non-archiving entries and absence of launch/archive
  actions are verified. Missing targets and app/archive variants stay findings.
- Missing DEVELOPMENT_TEAM is exempt only for real test-only projects whose
  every build configuration explicitly disables signing. Metadata requirements
  remain active; app projects and comment-only flags remain findings.
- Healthy controls preceded isolated defect probes. Self-test: 769/769;
  unittest suite: 312 tests, three optional skips. Strict self-scan and changed
  scan: 16 PASS, 28 UNMEASURED, zero findings. Rule catalogue check passed.
  No new rule IDs, network execution, commit or push.

## Swift method isolation (2026-10-09)

- Fixed `apple.observable_state_mutated_off_main` false positives for method-level
  `@MainActor`, including a preceding availability attribute and access modifier.
  An attribute on a neighbouring method/property or in a comment still cannot
  hide a mutation after `await`. No new check ID or execution of target code.
- Verified healthy controls before isolated attribute-removal/neighbor defects.
  Full self-test: 757/757; unittest suite: 308 tests, three optional skips.
  Strict self-scan: 16 PASS, 28 UNMEASURED, no findings.

## WPF dialog scroll topology (2026-10-08)

- [x] Added XML advisory `dotnet.wpf_dialog_unscrollable_auto_content`: simple
  height-limited, content-sized auto forms without a reachable scroll path.
  Whole-content scrolling and scrollable star content rows are structural
  healthy controls; no Windows/pixel approval. Dynamic/custom/local-list-only
  layouts stay unmeasured; template/collapsed/disabled probes stay detected.
- [x] 15 healthy/isolated-defect/unknown self-test controls; five CLI regression
  tests. Full self-test 753/753; full suite 306 tests, 303 passed, three optional
  skips. Generated catalogue current; strict self-scan no failures/advisories.
- [x] Public WPF guidance covers staged cancellation, snapshots, semantic slots
  and atomic writes. Existing source-bound proof contracts integrated with a
  project's isolated real-database regression runner: 35 checks. Healthy receipt
  before five separate missing/zero/failure/case/stale-source probes; all rejected.
- [x] Local branch `fix/wpf-dialog-scroll-20261008`; no commit or push.

## Godot scene ownership ordering (2026-10-07)

- [x] Corrected a reproducible false positive in `godot.add_child_before_configure`: native `Node.owner` must be set after parenting because its owner must be an ancestor.
- [x] Exact-property exemption only; later gameplay configuration and owner-like custom properties remain errors. Three added healthy/isolated-defect controls; public rule catalogue regenerated.
- [x] Full self-test: 713/713 probes; unit/contract suite: 298 tests, 295 passed and three optional skips. Native PackedScene generation remains valid instead of following an impossible fix suggestion.

## Godot CSV reference guard (2026-10-06)

- Extended `i18n.catalog_key_parity`: configured CSV catalogs are checked against literal `tr()` calls, scene text keys and explicit title/description/name/unlock key fields. Missing keys in both locales are detected even when catalog parity passes.
- Reference scope follows the nearest `project.godot` and configured valid CSV files. Unconfigured/dynamic/non-CSV references do not count as measured; existing catalog-parity coverage remains separate. Target code is never executed. Import freshness and rendered labels still require engine evidence.
- Nine added healthy/isolated defect/unknown controls; 645/645 total self-test probes. CLI tests verify four independent defects and cross-project isolation. Full suite: 297 tests, 294 passed and three optional skips. Full and changed-only scans: 13 PASS, 26 UNMEASURED, no blockers/advisories; generated catalog current. Existing unrelated working-tree changes are preserved.
- Clean baseline plus this change: 636/636 self-test probes; 297 unit/contract tests (294 passed, three optional skips); strict full scan 14 PASS, 25 UNMEASURED, no blockers/advisories; generated catalogue current.


## Vite secret replacement and field-device review (2026-10-05)

- Added Rust advisory `web.vite_define_secret`: direct secret-like replacements
  in `loadEnv` configurations. Six healthy/isolated defect/absent-scope controls;
  rule-kit schema, ID, fixture, mutation-effectiveness and budget gates passed.
- 636/636 self-test probes; 238 unit/contract tests (235 passed, one local handover provenance
  failure, two optional skips). Generated catalogue current; strict self-scan and changed-only have
  no blockers or advisories. Ignored local handover contains repository/signing
  identity for another active task and was preserved; full suite not green.
  No commit or push performed.
- Existing `rpi.io_without_timeout` no longer demands an unsupported Popen
  constructor timeout. Three healthy/defect/unknown controls retain blocking
  run detection and leave Popen-only lifecycles unmeasured.
- Public Raspberry guidance records writable lgpio notification directories,
  nonredundant writable binds and actual gpiochip access. Working-directory
  path relationships and real target GPIO/camera/upload delivery remain
  unmeasured by the current declarative format; no speculative rule added.


## Collider callbacks and evidence integration (2026-10-04)

- New advisory `godot.collider_write_in_physics_signal`: explicitly connected
  Area callbacks, typed onready collider references and direct local helpers.
  Deferred setters/helpers/connections stay healthy; dynamic flags, awaits and
  closures remain unmeasured. Cross-script reward paths require engine proofs.
- Healthy controls before five individual static defects; separate CLI checks
  verify three isolated regressions, exact locations and a 3D counterprobe.
- 603/603 self-test probes; 172 unit/contract tests, 170 passed and two skipped.
  Generated catalog, strict self-scan and changed-only passed with no blockers.
- Reusable guidance covers real pickup callbacks, fresh complete simulation
  receipts and balance-resource PCK/source parity. Human enjoyment and native
  device quality remain unmeasured. User authorized integration and main push.

## Godot-Trefferflächen und Eingaberouting (2026-10-04)

- Bestehende Mobile-Regel auf nächstes Projekt begrenzt, Konfigurationsabstände
  und Kommentare korrekt gelesen. Deklarierte Mindestgrößen sind kein
  Gerätenachweis; frühere pauschale 96–120-Empfehlung entfernt.
- Eingaberouting-Regel hatte zwei nicht funktionierende eigene Proben und
  beruhte auf Variablennamen. Eng auf explizite Full-Rect-Geschwister mit
  nativen Controls begrenzt. Unbekannte Geometrie/Verzweigungen ungemessen.
  IGNORE lässt durch; PASS und z_index sind kein Fix. Godot 4.7.1 bestätigte
  dies mit echten Viewport-Eingaben, ohne Enginefehler im isolierten Projekt.
- Gesund-/Einzeldefektproben: 574/574; 136 Unit-/Contracttests, 135 bestanden,
  ein optionaler Skip. Regeldokument aktuell, strikter Selbstscan und
  changed-only je 11 PASS, 24 ungemessen, null Blocker oder Advisories.
- Belegter Fehlalarm: MIN/MAX_TOUCH_SIZE/WIDTH/HEIGHT als UI-Geometrie vom
  Balance-Advisory ausgenommen; Touch-Schaden bleibt erkannt. Zwei zusätzliche
  gesunde/isoliert defekte Proben, vollständige Gates erneut bestanden.
- Öffentliche UI-Guideline und Katalog aktualisiert. Kein Commit/Push;
  gleichzeitig vorhandene Apple-, i18n- und Contract-Erweiterungen erhalten.


## SwiftUI-Aliasgrenzen (2026-10-02)

- Sechs gesunde Swift-Muster reproduzierten falsche Blur-Befunde: gleichnamige
  Bindungen in anderen Views, lokalen Blöcken sowie Funktions-/Closure-Parametern.
  Einfache Aliasse werden jetzt nach Block, Reihenfolge und Schattenbindung
  aufgelöst; keine vollständige Swift-Typ-/Datenflussanalyse behauptet.
- Isolierter Stand auf e3fc80a: 497/497 Selbsttestproben, 121 Unit-/Contracttests
  (120 bestanden, ein optionaler SARIF-Skip), generierte Regeldoku aktuell.
  Gesunde reale CLI-Probe Exit 0, einzeln geänderte Story-Quelle Strict Exit 1.
- Gleichzeitig vorhandene fremde CSV-i18n-Änderung bleibt uncommittet und wird
  nicht Teil dieses Slices oder seines veröffentlichten Regeldokuments.

## SwiftUI Story-Text / Modulgrenze (2026-10-02)

- Neues Offline-Advisory `apple.swiftui_sensitive_text_blur`: Blur an Story-Text
  mit spoiler/shield/redact-Steuerung; kein gerenderter Accessibility-Nachweis.
  Im alten Appcode zwei Befunde, nach sicherer Projektion null. Gesundes Paket
  vor isoliertem Titel-/Summary-Defekt: Exit 0, beide Defekte im Strict-Modus Exit 1.
- 488/488 Selbsttestproben grün; neue Regel mit 11 gesund/defekt/ungemessen-Proben.
- Godot-Modulgrenze repariert: 18 Funktions-ASTs exakt unverändert, drei Regeln
  nach `physics.py`, gemeinsamer Helper separat; sieben Pakettests bestanden.
- Privaten Bezeichner aus lokalem HANDOVER neutralisiert. Regelkatalog aktuell;
  121 Unit-/Contracttests (120 grün, ein optionaler SARIF-Schema-Skip),
  Changed-only ohne Blocker und Diff-Check grün. Ruff ist nicht installiert;
  Lint ungemessen. Main-Sicherung im laufenden Block freigegeben.

## Katalogparität bei Templatewerten und Service-Handover (2026-10-01)

- Reale flache DE/EN-Kataloge mit einer Begrüßung wie
  `welcome: \`Hallo, ${BRAND.name}\`` waren vollständig ungemessen.
  Der Parser akzeptiert jetzt schlichte Templatewerte und einfache
  Member-Referenzen; Zielcode und importierte Markenwerte werden nicht ausgeführt.
  Funktionsaufrufe, verschachtelte Templates, Spreads und berechnete Schlüssel
  bleiben ungemessen. Bestehende Regel-ID/Exit-/Schweregradverträge erhalten.
- Intakter realer Katalog vor isolierter Schlüsselentfernung/-ergänzung geprüft:
  gesund Exit0, beide Einzeldefekte im Strict-Modus Exit1 mit konkretem Schlüssel.
  Acht neue Referenz-/Defekt-/Unknown-Proben;463/463 Selbsttestproben bestanden.
-119 Unit-/Contracttests:118 bestanden/ein optionaler SARIF-Schema-Skip.
  Zunächst veraltete Regeldoku reproduziert (Registry134, Katalog133),
  anschließend generiert und vollständige Suite erneut bestanden.
  `gen_rule_docs.py --check` und Diff-Check bestanden. Changed-only und
  strikter Selbstscan:je11PASS/0FAIL/22UNMEASURED/0Blocker.
  Ruff auf dem verwendeten Startpfad nicht vorhanden; Lint ungemessen.
- Wiederverwendbare Service-Guideline trennt Env-Startweg, nachträglich
  eingelesene Prozessvariablen, HTTP-Readiness, Verarbeitungsfreigabe und echten
  Provider-/Kosten-/Speichernachweis. Nur eigene Unit neu starten, Dienst beim
  Sessionabschluss erhalten. Keine spekulative Runtime-Regel hinzugefügt.
- Dieser Patch bleibt lokal; kein Commit/Push beauftragt oder ausgeführt.
  Vorherige Main-Sicherungen unten gehören zu früheren freigegebenen Blöcken.

## Main-Sicherung und Integrationsnachweis (2026-10-01)

- Nutzer hat Commit/Push des geprüften Ruttla-Arbeitsstands auf main freigegeben.
  Enthalten sind die vorhandenen Linux-, WPF-, SMTP-, Literal-, Shell- und
  Browser-Supabase-Erweiterungen; keine fremden Änderungen zurückgesetzt.
- Generische Guideline zu Testpaketen: vorhandene XML-/Auftragsstruktur nutzen,
  bestätigten Produkttyp von noch unbestätigten Vertragszweigen trennen.
  Kein neuer Offline-Check behauptet eine Providerannahme oder Produktion.
- Private Projektbezeichnungen vor öffentlichem Push anonymisiert, bestehende
  Provenienz-Denylist um einen Hash ergänzt. Gesund-/Defektprobe getrennt prüfen.
  GetTempFileName-Begründung gegen offizielle .NET-Doku korrigiert; keine
  allgemeine 65.535-Dateigrenze für aktuelle .NET-Versionen behaupten.
- Abschlussgates bestanden: 119 Unit-/Contracttests (118 bestanden, ein
  optionaler SARIF-Schema-Skip), 442/442 Selbsttestproben, Regeldoku und Ruff.
  Wheel/sdist gebaut und mit Twine strikt geprüft; Collector/Ablauf im sdist,
  Linux/WPF-Regeln im Wheel. Frische Installation außerhalb des Checkouts:
  133 Regeln, 442/442 Proben, gesundes Webpaket Exit 0/defektes Exit 1.
  Strikter Vollscan: PASS 11, FAIL/BLOCKING/ADVISORY 0, UNMEASURED 21,
  SKIPPED 0. Isolierte Provenienz-Gesund-/Defektprobe bestanden.
- Abschließend Changed-only und Diff prüfen, dann mit Nutzerfreigabe main
  sichern. Aktuellen Commit/Remote-Gleichstand per Git lesen; historische
  „kein Commit/Push“-Abschnitte unten bezeichnen deren damaligen Abschluss.

## Linux-VPS / tzdata-Host-Zeitzone (2026-10-01)

- `linux.tzdata_host_timezone` als enges Offline-Advisory ergänzt: expliziter
  Host-Snapshot, localtime-Link auf Host, keine passende registrierte Vorlage.
  Drei gesunde Referenzen vor vier isolierten Defektproben; zehn ungültige oder
  unvollständige Eingaben bleiben ungemessen. Eigene Host-Vorlage bleibt gesund.
- Read-only-Collector und wiederverwendbarer 1blu/OpenVZ/Tailnet-Ablauf unter
  `docs/operations/1blu-vps.md`. Keine IPs, Hostnamen, Keys oder privaten
  Projektzugänge im öffentlichen Ablauf. Collector explizit starten; normale
  Scans führen weder SSH noch Zielcode aus. Aufnahme im sdist ergänzt.
- Tatsächlicher gesunder VPS-Snapshot: CLI Exit 0; isoliertes Host-Link-Mutant
  Exit 1 im Strict-Modus; fehlende Vorlagen Exit 2. Keine Live-Sabotage.
- Prüfung: 442/442 Selbsttestproben, 119 Unit-/Contracttests (118 bestanden,
  ein optionaler Skip), Regeldoku aktuell, Python-Parse und Diff-Check bestanden.
  Wheel und sdist gebaut; neue Regel im Wheel, Collector und Ablauf im sdist
  enthalten.
  Vollscan, strikter Selbstscan und Changed-only ohne Befunde, jeweils 21
  ungemessen. Bei diesem ursprünglichen Gate-Abschluss noch kein Commit/Push;
  spätere Git-Sicherung siehe oben.

## WPF-Regelpaket `dotnet` (2026-10-01)

- Neues Paket `src/ruttla/checks/dotnet/wpf.py`, `dotnet` von „ohne Paket“ zu Paketplattform. Vier Fehler (Run.Text ohne Mode, CommandParameter-Literal an Werttyp-RelayCommand, Style doppelt, `new Thickness(a, b)`), drei Hinweise (ComboBox-Template ohne `PART_EditableTextBox`, gebundene LayoutTransform-Skalierung, `async void` außerhalb von Event-Handlern). WPF erkannt am XAML-Namespace bzw. `using System.Windows`; Avalonia/MAUI ausgenommen.
- Belege aus einem WPF-Desktopprojekt (Linux-Host, Windows-Build nur in CI). Grün-Referenz dort: 5 bestanden mit echten Einheiten, 2 ungemessen.
- Contract-Tests zu R-011 nutzen jetzt eine Kunstplattform statt `dotnet`; der Report-Pfad `platforms_without_pack` hat damit keinen eigenen Subprozess-Test mehr (kein echtes Beispiel vorhanden).
- Prüfung: 421/421 Selbsttestproben; 119 Unit-/Contracttests, 118 bestanden, ein optionaler Skip; Regeldoku aktuell. `ruff` auf diesem Host nicht installiert — Lint nicht gemessen. Kein Commit/Push; vorhandene parallele Änderungen unberührt.

## SMTP-Nachweis und lange Stringliterale (2026-09-30)

- Vorhandenen SMTP-Check gehärtet: gesunde Referenz zuerst; aktiv ohne Host,
  leerer Host und deaktiviert mit Inline-Kommentar waren reproduzierbare
  False-Greens. TOML-Parser und typgeprüfte Felder, ungültiges TOML ungemessen.
  Befund/Fixtext trennt lokale Konfiguration von Remote-SMTP, Limits/Zustellung.
- `i18n.string_concatenation`: echter Changed-only-Lauf hing über drei Minuten
  im Regex; isoliertes gesundes 6-KB-Datenliteral überschritt ebenfalls den
  Diagnose-Timeout. Vollständige Stringtokens statt überlappender Quantifizierer;
  echte Verkettung nach langem Literal und escaped Quotes bleiben erkannt.
  30-KB-CLI-Regression prüft Gesund-/Defektfall jeweils mit fünf Sekunden Budget.
- Prüfung: 407/407 Selbsttestproben; 119 Unit-/Contracttests, 118 bestanden und
  ein optionaler Skip. Regeldoku aktuell; strikter Selbstscan und Changed-only
  ohne Befunde (11 bestanden, 20 ungemessen). Im geänderten Zielprojekt:
  Changed-only ohne Befunde; lokaler SMTP-Hinweis separat triagiert, kein
  Rückschluss auf funktionierende oder defekte Remote-Zustellung.
- Vorhandene unabhängige Änderungen erhalten; kein Commit/Push. Keine
  Offline-Vollständigkeitsbehauptung für Runtime-Mail oder VPS-Sicherheit.

## Browser-Supabase auf Remote-Dev-Hosts (2026-09-30)

- Additiver Web-Check `web.supabase_loopback_on_remote_dev_host`: erkennt eine statische Dev-Konfiguration mit externem Vite-Host und Browser-Supabase auf Loopback. Die tatsächlich gemessene Env-Datei wird nach Vite-Priorität gewählt; Secret-Werte erscheinen nicht im Befund.
- Reale Fehlerklasse: Ein über einen anderen Rechner erreichbares Dev-Frontend schickte OAuth zu `127.0.0.1:54321`; dieser Port kann einem anderen lokalen Supabase-Projekt gehören. Gesunde Cloud-URL und rein lokaler Host bleiben grün, zwei isolierte Loopback-Defekte werden rot, fehlende Hostliste bleibt ausdrücklich ungemessen.
- Prüfung: 391/391 Selbsttestproben, 118 Unit-/Contracttests (117 bestanden, 1 optionaler Skip), Regeldoku aktuell; strikter Selbstscan und Changed-only ohne Befunde. Laufende Prozess-Overrides, Reverse-Proxys und Portbelegung sind keine Offline-Aussage. Kein Commit/Push.

## Shell-Status und Integrationsnachweise (2026-09-30)

- `gate.pipe_swallows_exit_status`: Pipelines in Argument-Substitutionen von Filtern auf der Gate-Ausgabe getrennt. Reale verschachtelte Dateiauswahl bleibt gesund; äußerer Filter, Ausgabezuweisung und Statusabfrage im Argument bleiben rot. Vier gesunde und sechs isoliert kaputte Proben; tatsächliche Bash-Ausführung erhält Exit 0 bzw. 37.
- Öffentliche Guideline ergänzt: MCP-Registrierung, tatsächliche Session-Tools und lesend geprüfter Zugriff auf die Zielressource sind getrennte Nachweise. Offline-Regeln messen weder Authentifizierung noch Mailzustellung; direkter offizieller API-Zugang ist ein eigenständig prüfbarer Weg.
- Prüfung dieses Arbeitsstands: 385/385 Selbsttestproben, 118 Unit-/Contracttests (117 bestanden, 1 optionaler Skip), Regeldokumentation aktuell. Strikter Selbstscan und Changed-only: jeweils 11 bestanden, 20 ungemessen, keine Befunde. Die Regel ist eine begrenzte Syntaxprüfung; dynamischer Shell-Kontrollfluss und Heredocs bleiben offen. Vorhandene unabhängige Änderungen erhalten; kein Commit/Push.

## Server-only-Grenze (2026-09-30)

- Neue explizite Browser-Importgrenze: reale private Matching-/Zitatmodule vor Verlagerung erkannt. Laufzeitimporte, Barrel-Exports, dynamische Literalimporte und Worker-URLs werden verfolgt; Typimporte ausgenommen. Keine IP-Klassifikation aus Namen.
- 15 gesunde/isoliert kaputte Proben; ungeklärte Framework-/Alias-/berechnete Einstiege bleiben ungemessen. Ergänzende echte Build-Grenze ist Aufgabe des Zielprojekts; gesunder Build und isolierter privater Import im Zielprojekt separat geprüft.
- Artefakt-Gate: HTTP-Referenzadressen und AST-genau begrenzte `SelfTestCase`-Aufrufe sind keine lokalen Dateizugriffe. Echte Zugriffe daneben bleiben rot, auch auf derselben Zeile. Isolierte Gesund-/Defektproben ergänzt.
- Öffentliche wiederverwendbare Guideline und Katalogzuordnung ergänzt. Letzter Gesamtbestandslauf: 377/377 Gegenproben; 118 Unit-/Contracttests, 117 bestanden und ein optionaler Skip. Keine eigenen Commits/Pushes; parallele Aktualisierungen im gemeinsamen Repository erhalten.

## Entwurfswiederherstellung (2026-09-30)

- Neues Advisory `web.textarea_draft_memory_only`: echte flüchtige CV-/Profiltext- und Antwortfelder vor dem Fix erkannt; direkte useState-Textareas und passende Web-Storage-Lese-/Schreibpfade werden eng geprüft. Indirekte Hooks/IndexedDB bleiben bewusst ungemessen.
- Gesunde Referenz zuerst; fehlendes Speichern, fehlendes Wiederherstellen, falscher Schlüssel, fremdes Feld und Kommentar-Nachweis jeweils isoliert rot. Read-only-Anzeigen und indirekte Hooks werden nicht als geprüfte Wiederherstellung ausgegeben.
- Fehlerklasse durch echten Dev-WebSocket-Abbruch mit nachfolgendem automatischem Reload reproduziert. Die App-Reparatur wurde gesondert im realen Browser über Reload, Browser-Neustart, konkurrierende Tabs und tatsächlichen Quota-Fehler geprüft; keine künstlichen Bewerber-/Providerantworten.
- Öffentliche Web-Guideline um Entwurfsumfang, Save/Restore, Fehler/Löschung und Lifecycle-Gates ergänzt. Aktueller Gesamtbestand beim Lauf: 333/333 Gegenproben; 110 Unit-/Contracttests (109 bestanden, 1 optionaler Skip). Andere gleichzeitig vorhandene Änderungen bleiben erhalten.

## Web-/Katalogprüfung (2026-09-30)

- `web.touch_target_too_small`: dekorative Pseudoelemente und `line-height` sind keine realen Trefferflächen; gemischte Selektoren und kleine echte Controls bleiben erkennbar.
- `web.legal_pages_missing`: Markdown-Nennungen und Kommentare belegen keine Pflichtseiten. Quellenpräsenz bleibt eine Heuristik, keine rechtliche oder Browserprüfung.
- `gate.reads_from_gitignored_artifact`: direkt geschriebene Browserberichte/Screenshots gelten als Ausgabe; echte Reads auf derselben Zeile bleiben Befunde.
- `i18n.catalog_key_parity`: flache statische TS/JS-Locale-Konstanten ergänzt. Tatsächlicher DE/EN-Katalog bestanden; isoliert entfernter EN-Schlüssel erkannt. Keine Ausführung von Zielcode; dynamische/verschachtelte und JSON-Kataloge bleiben ungemessen.
- Katalog-Rationale zu Lokalisierung ergänzt; ausschließlich den historischen Healthy-Befund einer vorhandenen Godot-Szene korrigiert; private Roadmap-Bezeichnungen anonymisiert.
- Aktueller Gesamtbestand einschließlich separat vorhandener Apple-Erweiterung: 317/317 Gegenproben, 110 Unit-/Contracttests (109 bestanden, 1 optionaler Skip); Changed-only ohne Blocker, 11 bestanden/18 ungemessen. Kein Commit/Push dieses Arbeitsblocks.

## Fokusprüfung (2026-09-30)

- Additiver Check `apple.swiftui_async_data_focus_write`: direkte FocusState-Zuweisung nach `await` in Datenmethoden als Advisory. Erkennt zwei reale Bibliotheks-Refreshstellen; reine Datenladung, synchrone Rückkehr und gleichnamiger normaler State bleiben unbeanstandet.
- `self.`-Zuweisungen und Zuordnung zum konkreten Swift-Typ ergänzt; acht isolierte Gegenproben verhindern den Fehlalarm bei gleichnamigem gewöhnlichem State in einer anderen View.
- `brand.hardcoded_in_display`: technische Swift-Package-Modul-/Produktnamen bleiben unbeanstandet; sichtbarer SwiftUI-Markentext im selben Manifest wird weiterhin gemeldet (zwei neue Gegenproben).
- Prüfung dieses Fokus-Arbeitsstands: zunächst 330/330, abschließend 345/345 Selbsttestproben einschließlich gleichzeitig ergänzter Regeln; 110 Unit-/Contracttests beim Fokuslauf (109 bestanden, 1 optionaler Skip). Changed-only abschließend ohne Blocker, mit einem Advisory in der fremden server-only-Regelerweiterung (Referenz-URL als Build-Artefakt fehlklassifiziert). Eigene Fokus-/Package-Regeln bestanden. Kein Commit/Push dieses Fokus-Arbeitsblocks wegen gleichzeitig bearbeiteter unabhängiger Änderungen; diese bleiben erhalten.
- Keine Behauptung einer vollständigen Swift-Datenflussanalyse oder Geräteprüfung; indirekte Helper/Bindings und tatsächliche Modalität bleiben offen.

## Validierte Korrekturen (2026-09-29)

- Zwei additive Apple-Advisories: `apple.swiftui_invisible_focus_target` erkennt direkt fokussierbare transparente 1-Pixel-Ziele; `apple.release.scheme_test_action_empty` erkennt fehlende/leer gelassene Testaktionen im Shared Scheme bei vorhandenem Test-Target.
- Reale Gegenprobe: erster Check meldet drei Fokusflächen in einer tvOS-App; das Shared Scheme mit aktivem XCTest-Target bleibt grün. Xcode-Cloud-Aktionen und Zielplattformen sind remote und durch diese Offline-Regel nicht messbar.
- Prüfung: 110 Unit-/Contracttests (109 bestanden, 1 optionaler Skip), 283/283 Selbsttestproben, Regeldokumentation aktuell, strikter Selbstscan und `ruttla --changed-only --format agent` ohne Blocker. Main-Push am 29.09. vom Nutzer freigegeben.

## Validierte Korrekturen (2026-09-28)

- `protocol.version_bump_without_fallback`: Swift-Konformität dem konkreten Enum zuordnen; fremde JSONDecoder/Codable-Structs und CodingKeys lösen keinen falschen Befund mehr aus. Decoder-Fallback statt bloßem Unknown-Case empfehlen; Cross-file-/Laufzeitgrenzen ausdrücklich benennen.
- `apple.unguarded_module_import`: QuartzCore und MetalKit als Apple-Systemframeworks erkannt; gesunde Imports und isolierte Fremdmodulmutation ergänzt.
- Prüfung: 110 Unit-/Contracttests, 109 bestanden und 1 bestehender optionaler Skip; 259/259 Selbsttestproben für 104 Checks; generierte Regeldokumentation aktuell. Kein Commit/Push.

## Current Phase
P05 abgeschlossen (P00–P05 umgesetzt). P06 aktiv; Repository ist seit 2026-09-24 öffentlich.

## Last Completed (2026-09-24)
- P00 Anonymisierung, History-/Provenienz-Audit, Apache-2.0, Golden-Baseline
- P01 Verträge: Blocking-Modell, Report-Schema 1.1, Profil-Alias, Plattform-Registry, Regel-Metadaten
- P02 Paket `ruttla`, Shims, Aufteilung der Regelmodule, README-Ausschluss, Skip-Diagnose
- P03 CI-Matrix, Coverage-Floor, Benchmark, Fuzz-Tests, Regex-Performance-Fix
- P04 SARIF, --version/--list json/--explain, Workflow-Beispiel (ADR-0009)
- P05 README (en/de), CONTRIBUTING, SECURITY, CoC, CODEOWNERS, Templates, CHANGELOG, RULES.md
- LESSONS_LEARNED.md
- `web.empty_catch_block`: advisory Check für leere JS/TS-catch-Blöcke, mit broken/healthy Proben und False-Positive-Hinweis
- `ruttla update`: explizites pip-Update von GitHub `main`; normale Scans bleiben offline
- `python.compare_digest_unicode_password`: echte Unicode-Passwort-Fehlerstelle erkannt, UTF-8-kodierten Fix unbeanstandet; Golden-Baseline berücksichtigt weiter nur historische Checks

## Next Unblocked Task
- P06-T001 Finding-Fingerprint (Basis `ruttla/v1` in SARIF existiert)
- Performance: restliche Hotspots (siehe docs/PERFORMANCE_BUDGET.md)

## Blockers (nur für Veröffentlichung)
- P08: neue, bereinigte Git-Historie vor Visibility=Public (docs/audits/HISTORY_AUDIT_2026-09-24.md)
- P04-T003: Code-Scanning-Upload braucht ein öffentliches Fixture-Repo oder GitHub Code Security
- Trademark-Kurzcheck für „Ruttla“ vor 0.1.0

## Validation State
<!-- ruttla:counts:begin -->
- Tests gesammelt: 681 (Collect, nicht ausgeführt)
- self-test: 1239/1239 Proben, 223/223 Checks in beiden Richtungen
<!-- ruttla:counts:end -->
- self-scan strict: Exit 0
- coverage: 87 % gesamt (Kern 86 %), CI-Floor 86 %
- wheel/sdist: gebaut, frische Installation getestet

## Last Updated
2026-09-24
