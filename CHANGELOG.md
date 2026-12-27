# Changelog

Format: Keep a Changelog; versions: SemVer (ADR-0007). Rule IDs are listed
when added, changed or deprecated.

## 1.0.0

### Added

#### Difference gate over a public corpus (2026-12-24)
- `scripts/diff_corpus.py` compares file inventory and platform detection between Python and the Rust
  engine, and the findings of every declarative rule with `tests/golden/engine_corpus.json`. The corpus
  consists of the fixture packs, six mixed projects and the rules' own probes.
- `scripts/engine_gate.py` runs it as its last step, also in CI. The gate measures free disk space before
  building (`--min-free-gb`, default 2) and always removes the corpus work folder.
- `scripts/release_gate.py` uses it for K4. The previous call failed whenever no port was in progress.

#### New rule for animated GLB models (2026-12-24)
- `assets.glb_animated_unskinned_parts` reports animated models built from many separate meshes
  without a skin.

#### Documentation is checked against the code (2026-12-24)
- `tests/test_docs_gate.py` compares both READMEs, `docs/CONTRACTS.md` and `docs/AGENT_SETUP.md` with the
  real CLI and the file tree: commands, options and their fixed values, exit codes and their meaning,
  file names, links and format names.
- `README.de.md` corrected: untracked files ignored by Git are not scanned, exit 1 means a blocking
  finding, `ruttla hub` and `--allow-network` also use the network, module paths.
- `scripts/gen_counts.py` reports a test module that cannot be imported as not measured (exit 2)
  instead of counting it as one test.

#### AI generation safeguards in store apps (2026-12-22)
- Added advisory `store.ai_generation_safeguards_missing`: a mobile app project
  calls an image generation API without its own moderation call or without a
  reporting path (App Review Guidelines 1.2). Observed as a real rejection.
  Filter coverage and effectiveness remain unmeasured.

#### Synchronous reads of Main-Actor properties (2026-12-02)
- Added advisory `apple.mainactor_static_getter_from_enum` for direct static
  String reads from computed getters in plain enums. The rule accounts for
  explicit isolation, nonisolated static members, local type shadows, and
  recognized MainActor defaults. Native Swift compilation verifies broader
  actor isolation.

#### Web PWA/Asset checks & module split (2026-11-20)
- Added advisory `web.pwa_workbox_api_bypass`: flags `VitePWA` `workbox` configurations missing both `/api/` navigation exclusion (`navigateFallbackDenylist` / `navigateFallback: null`) and `NetworkOnly` runtime caching when frontend code calls `/api/`.
- Extended `web.server_only_reaches_browser` to recognize `.json`, `.webp`, `.gif`, `.ico`, `.scss`, `.sass`, `.less`, and `.woff` asset imports without blocking graph traversal.
- Split `src/ruttla/checks/web/rules.py` into `pwa.py`, `layout.py`, and `legal.py` (`rules.py` now 605 lines) and regenerated `docs/RULES.md`.
- Hardened registry baseline/golden verification (`tests/golden/check_ids.txt`, `tests/golden/check_ids_removed.txt`, `tests/test_baseline.py`, `tests/test_golden.py`).

#### Physical safe-area spacing ownership (2026-11-04)
- Added advisory `web.safe_area_margin_padding_doubled`: same physical inset in
  margin and padding of one CSS declaration block, including local shorthand
  expansion and important overrides. No new blocking default or target execution.
- Healthy/isolated-defect, lexical, scope, unknown and CLI policy cases; device
  geometry, native inset behavior and cross-block cascade remain unmeasured.
- Repeatable offline verification: `scripts/verify-safe-area.py`.
- Narrowed ignored-artifact scanning for inert register/result/finding metadata
  and docstrings; healthy/isolated-read controls retain executable dependencies.

#### Aggregate proof writer coverage (2026-11-02)
- Added warning `quality.contract_proof_without_runner_writer`, relating explicit
  proof IDs to actual Python receipt writers reached by shell/Python aggregate runners.
- Healthy, original-defect, absent-subject and lexical/scope controls; unsupported
  orchestration stays unmeasured. No target execution or new hard default rule.
- Public scope and false-positive boundaries: `docs/PROOF_RUNNER.md`.

#### Derived runtime proof inputs (2026-11-01)
- Version-1 proof contracts accept `source_globs`, `exclude_globs` and scoped
  `include_ignored_globs` alongside unchanged exact `sources` lists. Each
  snapshot derives a deterministic input set using local Git plumbing.
- New files and removals invalidate receipts. Missing mandatory inputs, empty
  selection and unavailable inventories report invalid input (ERROR/exit 3),
  with an action message rather than a scan traceback. Stale receipts remain
  FAIL/exit 1; malformed-schema handling is preserved.
- Existing rule/receipt IDs and formats remain stable; no target-code execution,
  network access, telemetry or new hard default rule.

#### Godot scroll gesture coverage advisory (2026-11-01)
- Added `godot.scroll_without_drag_probe`: scroll lists with buttons/cards
  warn when their nearest Godot project has no drag-scroll probe call.
- Candidates are counted independently of findings. Missing subjects remain
  unmeasured; programmatic visibility, comments, strings, method definitions
  and probe-internal calls cannot substitute for an application call.
- Source presence only, offline and advisory by default. Custom gesture tests
  using other method names need review; runtime/device success is not inferred.

#### Finalized ZIP validation (2026-10-26)
- Added advisory `python.zip_crc_before_writer_closed`: literal writable
  ZipFile contexts must close before final CRC validation. Imported aliases,
  reader shadows, rebinding and deferred scope have bounded controls.
- Documented portable byte-exact preset restoration and separate Godot
  packaged-resource/editor versus exported-runtime proof. Account-token and
  public-readiness lessons remain guidance where offline inference is unsafe.

#### Local Swift package prerequisites (2026-10-22)
- Added advisory `apple.swift_package_local_dependency_missing` for direct
  literal local dependencies whose Package.swift is absent before resolution.
- Healthy installed packages precede missing-directory/manifest controls;
  dynamic/interpolated/external paths and source examples remain unmeasured.
- No repository access, target-code execution or native-build claim.

#### Godot: typed lambda over freed objects (2026-10-14)
- New TOML rule `godot.typed_lambda_on_freed_objects` (error): a `filter`/`any`/`all`
  lambda with a typed parameter that checks `is_instance_valid` fails on the
  conversion of a freed object before the check runs. `Variant` is excluded.
- Fail and pass fixtures; old project state reports one finding, the fix none.

#### Explicit XCFramework architecture inspection (2026-10-13)
- Added an opt-in offline Mach-O/fat/ar-to-XCFramework metadata checker and
  operation guide, preserving normal inventory and size limits. Unknown inputs
  remain unmeasured; no target execution or default rule registration.
- Added six tests and actual healthy/single-defect controls. Native build,
  installation, start, interaction and screenshot evidence remain separate.

#### Integration evidence and storage guidance (2026-10-10)
- Added authenticated Realtime/cross-account controls, account cache isolation,
  independent UI persistence checks and bounded native replay evidence.
- Documented canonical contract freeze, recovered-worker failures, real Android
  compiler versus runtime proof and measured, permission-bound cache retention.
- Documentation only; no new rule, runtime execution, exemption or publication.

#### Simulator environment evidence (2026-10-09)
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

#### WPF dialog scroll topology (2026-10-08)
- Added advisory `dotnet.wpf_dialog_unscrollable_auto_content`: XML topology
  detects simple height-limited, content-sized auto forms without a scroll path.
  Whole-content ScrollViewer and star content rows are healthy structural controls.
  Disabled, collapsed and resource/template-only scroll paths do not hide defects.
  Dynamic sizing, custom controls and local list-only scrolling remain unmeasured.
  Python is necessary for ancestry/row relationships; regex rule v0 cannot express
  that scope safely. No target code is executed, and no native UI approval claimed.
- Public WPF guidance covers viewport/button reachability, staged cancellation,
  persistent-board snapshots and atomic slot-safe writes. Existing runtime-proof
  contracts cover source freshness for project database tests, not native UI.
- Local branch only; no commit or push.

#### Capacitor plugin thenable and required-reason APIs (2026-10-07)
- Added `web.capacitor_plugin_resolved_from_promise` (warning, TOML). A
  Capacitor plugin proxy answers `then`; returning it from an async arrow or a
  `.then` hangs forever. Found on device in Merkma (blank app, all tests
  green). Four fixtures; fires on Merkma's broken revision, silent on the fix.
- Added `apple.required_reason_api_undeclared` (error, Python: resolves local
  SPM packages from `Package.swift`, including under `node_modules`, and
  compares their Swift sources with package and app privacy manifests, plus
  the manifest's presence in `project.pbxproj`). Missing local packages and
  macOS-only apps are unmeasured. Package paths and links that resolve outside
  the scan root are never read (unmeasured). Nine self-tests plus three root
  boundary tests. Real positives: Merkma
  (`@capacitor/preferences` → `UserDefaults`) and eight iOS repos without any
  `PrivacyInfo.xcprivacy`.
- Added `web.capacitor_oauth_without_native_return` (entry was missing since
  2026-10-07, commit 4a722a8).
- Public guideline families `capacitor-plugin-thenable`, `required-reason-api`;
  catalogue regenerated.

#### REST mock select projection (2026-10-06)
- Added `web.rest_mock_ignores_select` (warning, Python: the finding is the
  absence of `select` handling in a file, which the lookaround-free engine
  regex cannot express). A Playwright mock that answers `/rest/v1/` with full
  rows hides pages that read columns their query never selects. Three
  healthy/defect/unmeasured fixtures; measured against a real broken and fixed
  harness and one further real finding. Guideline section and public
  guideline family `rest-mock-select` added; catalogue regenerated.

#### Godot CSV reference guard (2026-10-06)
- Extended `i18n.catalog_key_parity`: configured CSV catalogs are checked against literal `tr()` calls, scene text keys and explicit title/description/name/unlock key fields. Missing keys in both locales are detected even when catalog parity passes.
- Reference scope follows the nearest `project.godot` and configured valid CSV files. Unconfigured/dynamic/non-CSV references do not count as measured; existing catalog-parity coverage remains separate. Target code is never executed. Import freshness and rendered labels still require engine evidence.
- Nine added healthy/isolated defect/unknown controls; 645/645 total self-test probes. CLI tests verify four independent defects and cross-project isolation. Full suite: 297 tests, 294 passed and three optional skips. Full and changed-only scans: 13 PASS, 26 UNMEASURED, no blockers/advisories; generated catalog current. Existing unrelated working-tree changes are preserved.

### Changed

#### Large workspace scans and release documentation (2026-12-27)
- The English and German README release lines are generated from the package version.
  The K2 marker scan reports its own result alongside the 1.0.0 version check.
- Large workspace scans avoid a full source search per brand or catalogue key.
  Apple release checks share file listings and parsed project settings within a
  scan. SwiftUI text checks locate conditional bindings without rescanning
  each preceding source prefix.
- Credential patterns with fixed prefixes are selected once per file. The
  Netlify rule reads shell, Make and package candidates. The comparison
  inventory retained all 5,118 findings and took 59.12 s, down from 88.81 s.

#### Hit rate of every rule with open findings (2026-12-26)
Up to ten findings per rule were sampled across 128 local repositories and judged at the source. The table is
`docs/audits/hit-rate.tsv`; the threshold, fixed beforehand, is 80 % from five samples on.

- `scripts/hit_rate.py` scans a list of repositories, draws a repeatable sample round robin and compares two scans,
  including the findings a changed rule lost. `tests/test_hit_rate.py` keeps rules below the threshold at `info`.
- About 40 rules corrected. The largest groups: JSX tags were cut off at the arrow of `=>`
  (`web.a11y_missing_label`), text from local packages or system modules counted as missing
  (`apple.unguarded_module_import`), any address counted as an endpoint (`web.hardcoded_endpoint`), and a value set
  after `add_child()` counted even when no `_ready()` reads it (`godot.add_child_before_configure`).
- `protocol.version_bump_without_fallback` now also measures Rust `pub enum`, which it silently skipped before.
- `apple.string_localized_in_swiftui` is *not measured* unless the project sets `.environment(\.locale, …)`.
- `secrets.hardcoded_credential`: values made of words only are a warning, declared dummies are dropped. Names such as
  `password`, `secret`, `jwt` and `session` keep the previous behaviour. A PEM header counts unless it is a search
  pattern or a template.
- Lowered to `info`: `quality.duplicate_literal_list`, `quality.display_text_as_anchor`,
  `gate.reads_from_gitignored_artifact`, `brand.derived_asset_named_after_brand`, `godot.warning_in_hot_loop`,
  `web.path_normalize_keeps_double_slash`.
- The frozen projection changed for five of these severities, one decorative symbol and one rule that is now not measured.

#### Comments are stripped once per file and run (2026-12-26)
- `discovery.strip_comments` is cached for the duration of a run. Before, every check stripped every file
  again, which made up most of the run time of a small web project. Findings are unchanged.
  Median of five runs: 80 files 5.38 s → 1.70 s, 2,072 files 14.22 s → 6.45 s.

#### Performance measured on real projects, budget test without a clock (2026-12-25)
- `scripts/measure_repo.py` times full CLI scans with the release engine: warm-up, median of five runs, only
  while other processes leave the machine quiet (otherwise exit 2, not measured).
- `tests/test_performance.py` no longer measures elapsed time. It applies `python.regex_quadratic_line_start`
  to every module under `src/ruttla`, including those a self-scan skips.

#### Fewer rules block without a profile (2026-12-24)
- **Behaviour change:** 20 rules no longer block a project without a profile, because a legitimate
  counterexample exists for each. They still report `error` and still block with a profile or `--strict`.
- Three rules now block without a profile, because the code cannot build or parse:
  `dotnet.wpf_thickness_two_args`, `dotnet.wpf_style_set_twice`, `godot.theme_override_slash_syntax`.
  Their matching was narrowed first (strings, comparisons, other UI frameworks, conditional code).
- `apple.system_font_relative_to` is not measured when the project defines its own overload;
  `sql.plpgsql_outside_block` skips Oracle scripts next to PostgreSQL files.
- `docs/audits/hard-rules.tsv` records the verdict and reason per rule; `tests/test_hard_rules.py` fails
  when a rule becomes blocking without an entry.

#### Package and engine versions stay in step (2026-12-24)
- `scripts/engine_gate.py` fails when `X.Y.Z` of `__version__` and `engine/Cargo.toml` differ,
  also without a Rust toolchain. Pre-release suffixes are ignored.
- Ruttla reads `ruttla-engine --version` before using a binary. Another major version, or a binary
  that reports none, ends the run with exit 3 instead of running it. `--engine off` still works.

#### Verified installer bootstrap (2026-12-24)
- Both standalone installers verify the release manifest against `SHA256SUMS`
  before installing the package from its 40-digit commit archive.
- Installers and `ruttla update` announce the switch from stable to nightly in
  auto mode only when both stable metadata files return HTTP 404. Incomplete
  releases, including missing engine checksums on supported targets, stop installation.

#### Rule format frozen as `ruttla-rule/1` (2026-12-24)
- Declarative rules use `format = "ruttla-rule/1"` (ADR-0012), described by `schemas/rule-1.schema.json`.
  `ruttla-rule/0` has the same content, is deprecated and stays readable for 1.x; `ruttla rule test` prints a hint.
- An unknown or missing format version names the file, its version and the readable versions
  (exit 3), also when the rule contains keys of a newer format.
- `ruttla hub submit` and `ruttla hub build` accept new versions only with `/1`; published packages are unaffected.
- `docs/CONTRACTS.md` also covers the rule format, the self-test export and the stats export.

#### Report, profile and baseline contracts frozen (2026-12-24)
- **A `[severity]` key that matches no rule is now an error** (exit 3, `invalid_config`). It was
  ignored silently, so a typo in a check ID had no effect. IDs under `hub.` are exempt.
- `schemas/report.schema.json` describes the `baseline` object, which reports already carried.
  `tool` is marked deprecated; it stays for 1.x.
- `docs/CONTRACTS.md` documents every profile key, the baseline format and every agent record.
- Golden files cover the JSON report, agent format, SARIF, profile and baseline.

#### Exponential backtracking in Python regex (2026-12-24)
- `python.regex_quadratic_line_start` also reports a repeated group that accepts whitespace at
  both edges, such as `(?:\s*a\s*)+;` (exponential time). Anchors, lookarounds, atomic groups and
  possessive quantifiers are respected; a group at the end of the pattern counts only under
  `re.fullmatch`. The check ID is unchanged.
- f-string patterns are now judged by this rule; interpolated parts are treated as unknown text.

### Fixed

#### Missed findings and an unbounded read (2026-12-27)
- `secrets.hardcoded_credential` drops values that call themselves a dummy only in test, script and example
  paths. Elsewhere they stay visible as a warning: `gate` or `debug` also occur in shipped keys.
- `supabase.verify_jwt_off_without_signature_check` ends a declaration at the next statement that is not
  indented, such as `Deno.serve(…)`. A helper that only logs the signature no longer counts as a check
  because the entry point signs outgoing data.
- `assets.glb_animated_unskinned_parts` reads at most 16 MiB of JSON. The length comes from the file itself
  and could reserve up to 4 GiB. Larger models are not measured.
- `scripts/quickstart_check.py` removes its work folder on Windows as well.

#### False positives fixed, severities and thresholds explained (2026-12-24)
- `gate.pipe_swallows_exit_status` honours an earlier `set -o pipefail` (until `set +o pipefail` or the
  next workflow step) and `.SHELLFLAGS` in Makefiles. A comment mentioning `pipefail` no longer hides a finding.
- `web.legal_placeholder` accepts `info [at] example [dot] org`.
- `powershell.readonly_automatic_variable` no longer reports casts such as `[string]$PID`. A bare
  `[int]$PID,` line inside a multi-line `param` block looks the same and is no longer reported either.
- `apple.release.app_category_missing` examines macOS targets only.
- `apple.observable_state_mutated_off_main` and `apple.mainactor_missing_on_observable` are not measured
  when the project isolates to the main actor by default.
- The Supabase migration rules ignore subfolders, which the CLI does not read.
- `shell.xdg_home_relative` ignores help text in `echo`/`printf`, backtick substitution and emptied variables.
- `apple.api_availability_unguarded`: `tabViewBottomAccessory` needs iOS 26; the entry never matched before.
- Rules that grade single findings differently explain it in `severity_note`, shown by `--explain` and in
  `docs/RULES.md`. Thresholds in checks are named constants. `tests/test_rule_metadata_honesty.py` checks both.

#### Fix hints checked against vendor documentation (2026-12-24)
- `docs/audits/fix-sources.tsv` lists every rule whose fix hint names an API, command or option, with
  a source per entry. `scripts/check_fix_sources.py` validates the list; with `--allow-network` it
  loads each source and looks for the named terms.
- `web.pwa_workbox_api_bypass`: the hint recommended `urlPattern: /^\/api\//`, which never matches
  because Workbox tests a RegExp against the full URL. It now recommends a match function, and the
  check reports the anchored pattern as ineffective.
- `web.sms_gsm7_unicode_overflow`: `€` is part of the GSM-7 extension table and counts twice; the hint
  no longer asks to replace it.
- `web.stripe_deposit_immediate_capture`: no fixed fee amount any more.

#### Fewer false positives in eight noisy rules (2026-12-24)
Measured by sampling findings across about 110 local repositories.

- `brand.hardcoded_in_display`: a multi-word project name is matched as a phrase, not word by
  word; nested packages no longer add brands when the root package has a name; Python
  docstrings, module imports, docs, archives and tests are not display text.
- `i18n.catalog_key_parity`: Apple catalogs are compared per folder, so two apps in one
  repository no longer miss each other's keys. A concatenated prefix is not a key.
- `i18n.orphan_catalog_keys`: keys built by format string, concatenation or template count as
  used within their namespace; plural suffixes belong to their base key.
- `i18n.literal_in_markup`: keys from `.xcstrings` catalogs are recognised (projects with only
  such a catalog are now measured); docs, archives and tests are skipped.
- `i18n.string_concatenation`: tests, `scripts/`, `tools/`, SQL fragments and authorization
  headers are not display text.
- `web.emoji_in_display_text`: docs, archives, tests and scripts are skipped.
- `apple.print_in_production`: command-line programs may write to stdout.
- `docs.trailing_whitespace`: exactly two spaces after text are a Markdown hard line break.

The frozen fixture projection was updated for two reviewed effects: `.xcstrings`-only fixtures are
now measured by `i18n.literal_in_markup`, and the package name `shop` is no longer a brand.

The pre-commit hook now also checks the generated counts and admits changed declarative rules
only through `ruttla rule test`.

#### Web state scope and behavior evidence (2026-10-18)
- Corrected `web.loading_without_null_state` false positives for ordinary
  dialog/activity/checkbox booleans. Only explicit nullable-boolean contracts
  with literal initializers are reviewed; indirect semantics stay unmeasured.
  Existing check ID, info severity and blocking behavior are preserved.
- Added healthy, isolated-defect, unknown-scope and CLI regression controls.
  Public guidance now covers local versus server PIN protection, awaited saves,
  startup/background failures and current named runtime receipts.
- Validated existing evidence contracts with an external reference runner and
  separate runtime/receipt counterprobes. No new default execution or auth rule.

#### Native test project and technical-string scopes (2026-10-09)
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

#### Swift method isolation (2026-10-09)
- Fixed `apple.observable_state_mutated_off_main` false positives for method-level
  `@MainActor`, including a preceding availability attribute and access modifier.
  An attribute on a neighbouring method/property or in a comment still cannot
  hide a mutation after `await`. No new check ID or execution of target code.
- Verified healthy controls before isolated attribute-removal/neighbor defects.
  Full self-test: 757/757; unittest suite: 308 tests, three optional skips.
  Strict self-scan: 16 PASS, 28 UNMEASURED, no findings.

#### Brand candidates skip app plugin packages (2026-10-07)
- `_brand_candidates` no longer reads brand words from a `package.json` that carries a Capacitor (`capacitor.ios`/`.android`) or Cordova plugin manifest. A local plugin named `merkma-apple-sign-in` turned "apple" and "sign" into brand anchors, and every "Mit Apple fortfahren" became a `brand.hardcoded_in_display` finding (18 in Merkma, now 0, check still measured). Three new controls: plugin words pass, the real brand next to a plugin still fails, a nested package without plugin manifest still counts.

#### Godot scene ownership ordering (2026-10-07)
- `godot.add_child_before_configure` no longer treats native `Node.owner` after parenting as late gameplay configuration. Owner must be an ancestor, so the old fix direction was invalid for PackedScene builders. Later custom configuration remains detected; three new healthy/defect controls.

### Deprecated

- `ruttla-rule/0` declarative rule format (use `ruttla-rule/1`; readable for 1.x, removal not before 2.0).
- JSON report `tool` field (`master_quality_gate`; use `tool_name` = `ruttla`, removal not before 2.0).
- Legacy shims `master_gate.py` and `core.py` (use `ruttla` or `python -m ruttla`; kept for 1.x).
- Legacy profile filename `.qualitygate.toml` (use `.ruttla.toml`; kept for 1.x, removal not before 2.0).

### Upgrade from 0.x

- **Finding severity (since 2026-10-30):** Per-finding severities (for example downgrades in test files) are preserved unless `[severity]` in `.ruttla.toml` explicitly overrides the rule; an `info` finding is raised only by `error`, not by `warning` (`docs/CONTRACTS.md`).
- **Profile `[severity]` validation:** Any `[severity]` key matching no known rule (except `hub.*`) now exits `3` (`invalid_config`) instead of being silently ignored.
- **Default-blocking rules without a profile:** 20 rules no longer block without a profile (they remain `error` and block with a profile or `--strict`), while 3 rules (`dotnet.wpf_thickness_two_args`, `dotnet.wpf_style_set_twice`, `godot.theme_override_slash_syntax`) now block without a profile.
- **Deprecated 0.x shims and names:** Replace `master_gate.py` / `core.py` with `ruttla` (`python -m ruttla`), `.qualitygate.toml` with `.ruttla.toml`, `ruttla-rule/0` with `ruttla-rule/1`, and JSON `tool` with `tool_name`.

## [Unreleased] — 0.1.0 (public preview)

### Added
- `web.vite_define_secret`: Rust advisory for direct secret-like `process.env` replacements through `JSON.stringify(env.KEY)` in `loadEnv` configurations, including aliases without a `VITE_` prefix. Healthy, isolated defect and absent-scope controls; no claim about actual secret values or bundle usage.
- `ruttla rule test PATH…`: conformance kit for declarative rules (schema, ID clash, fixtures, untested exclusions, runtime budget), each rule loaded in isolation (P10-T009).

### Fixed
- `rpi.io_without_timeout`: no longer recommends the unsupported `timeout` constructor argument for asynchronous `subprocess.Popen`. Direct blocking convenience calls remain checked; Popen-only lifecycles stay unmeasured. Healthy, defect and unknown counterprobes added.
- `ruttla update`: reads releases via direct download URLs (`releases/latest/download`, `releases/download/nightly`) instead of the GitHub API, which allows 60 unauthenticated requests per hour and IP (`HTTP 403 rate limit exceeded` on a shared CI runner).
- `ruttla-engine`: evidence and `exclude on = "line"` are computed once per line, not per hit. Many hits on one long line (minified file) were hits × line length — 22 s for 100 KB.
- `ruttla-engine`: a pattern over the `regex` size limit is reported as too large, no longer as lookaround.
- `ruttla-engine`: `scope.extensions` and fixture paths with `\`, `:` or NUL are rejected at load. `..\x` and `C:/x` passed the `/`-only check and escape the fixture directory on Windows; an extension like `.py/../x` became a path in the kit's stress files.
- `web.hardcoded_endpoint`, `web.secret_reaches_browser`: one `pass` fixture per exclusion; the exclusions were untested.

### Changed
- `godot.balance_value_in_code`: exclude explicitly named touch width/height/size bounds from gameplay balance advisories; touch damage remains detected. Healthy geometry and isolated damage probes added.
- `godot.mobile_button_touch_target_too_small`: scope scenes to the nearest portrait project, accept normal configuration whitespace/comments, and distinguish declared minima from actual platform hit regions. Remove the invalid universal 96–120-unit recommendation.
- `godot.ui_container_masks_buttons`: replace name-based guesses with a bounded fresh Full-Rect sibling pattern. IGNORE passes through; PASS and z-index do not repair sibling input. Unknown geometry and dynamic setup remain unmeasured. Healthy/isolated defect and native Godot input probes validated.
- Split the final three Godot physics checks into their own module without changing function ASTs, rule IDs or behavior; the package monolith gate now passes. Remove a private app identifier from the public handover.
- `i18n.catalog_key_parity`: read template string values with plain text and simple member substitutions. A central brand in a greeting no longer hides an otherwise flat catalogue. Missing/extra keys remain findings; interpolation calls, nested templates, spreads and computed keys remain unmeasured. Target code is never executed.
- Integration guidance distinguishes a sample payload's demonstrated product branch from unconfirmed target-product contracts. Public provenance is anonymised and the hash guard extended; the temporary-file rationale no longer implies a legacy file-count limit on current .NET.
- `i18n.string_concatenation`: replace overlapping literal quantifiers with complete string tokens; a healthy 6 KB data literal previously stalled the scan. Long-literal and following-defect probes plus a bounded CLI regression prevent recurrence.
- `web.supabase_email_login_without_smtp`: parse TOML instead of regex fragments; enabled SMTP needs a nonempty host, commented `enabled=false` stays disabled, invalid configuration remains unmeasured. Diagnostic distinguishes local configuration from unmeasured remote SMTP and delivery.
- `i18n.orphan_catalog_keys`: zur Laufzeit zusammengesetzte Schlüssel in Template-Strings (`app.sort${x}`, `overview.${k}Hint`) zählen als benutzt, sofern das Blatt mindestens drei feste Zeichen trägt; reine Platzhalter sprechen nichts frei.
- `web.a11y_missing_label`: `<label for=…>`, umschließendes `<label>` und `data-i18n` an Knopf/Link (auch im Kind-Element) zählen als Beschriftung — der Fix-Text empfahl `<label for>`, der Check erkannte es nicht. `data-i18n` an Eingabefeldern bleibt ein Befund.
- `brand.hardcoded_in_display`: Swift PackageDescription module/product/dependency names are technical contracts; visible SwiftUI text in the same file remains checked. Includes separate healthy and broken probes.
- `i18n.catalog_key_parity`: supports flat static TS/JS locale constants in catalog paths, including typed dictionaries and member references. Dynamic, nested and JSON catalogs remain unmeasured; target code is never executed.
- `apple.project_settings`: `LastUpgradeCheck`-Schwelle auf Xcode 27.0 (2700) angehoben.

### Added
- `godot.collider_write_in_physics_signal`: bounded advisory for attached typed collider assignments in explicitly connected Area physics signals, including direct local helpers. Deferred writes/connections remain healthy; dynamic flags, awaits and closures remain unmeasured. Real cross-script pickup rewards need engine-backed project contracts. Healthy controls precede isolated disabled/shape/helper/signal defects; no target code execution.
- `apple.swiftui_sensitive_text_blur`: bounded advisory for title/summary/tagline Text rendered with a spoiler/shield/redact-controlled blur. Healthy controls and isolated title/summary probes verify the concrete source pattern; actual VoiceOver, transitions and metadata provenance remain unmeasured.
- `linux.tzdata_host_timezone`: offline advisory for an explicitly captured Linux host whose localtime link uses `Host` without a registered tzdata template. Healthy UTC/custom-template controls, isolated Host defects and unknown-input probes included. Read-only collector and reusable 1blu/OpenVZ/Tailnet setup procedure added; no automatic SSH or host execution during scans.
- `dotnet.temp_file_name_with_suffix` (Hinweis): `Path.GetTempFileName() + ".ext"` legt die .tmp-Datei an und lässt sie liegen. Belegt in einem WPF-Desktopprojekt (ICS-Export); Altstand rot, Fix grün.
- `dotnet.data_path_single_source` (Hinweis): `GetFolderPath(SpecialFolder.ApplicationData/LocalApplicationData/CommonApplicationData)` in mehr als einer Datei = Datenort ohne eine Quelle. Belegt in einem WPF-Desktopprojekt (11 Aufrufe in 8 Dateien, gefunden beim Umzug der Daten in den festen Installationsordner); Altstand rot, Stand mit `AppPaths` grün. `MyDocuments` u. ä. (Dialog-Startordner) zählen nicht.
- Neues Regelpaket `dotnet` (WPF): `dotnet.wpf_run_text_binding_without_mode`, `dotnet.wpf_commandparameter_literal_to_value_type`, `dotnet.wpf_style_set_twice`, `dotnet.wpf_thickness_two_args` (Fehler) sowie `dotnet.wpf_combobox_template_without_editable_part`, `dotnet.wpf_layouttransform_ui_scaling`, `dotnet.async_void_outside_event_handler` (Hinweise). Belegt in einem WPF-Desktopprojekt: Fehler, die sonst erst im Windows-CI-Build oder beim Öffnen der Ansicht auffallen. Avalonia-/MAUI-XAML und -C# bleiben außen vor; `dotnet` ist damit keine Plattform ohne Paket mehr.
- `web.supabase_loopback_on_remote_dev_host`: erkennt eine statische Browser-Supabase-Loopback-URL bei extern erreichbarem Vite-Dev-Host; Env-Priorität, lokale Gegenprobe und isolierte Defektproben enthalten. Laufzeit-Overrides und reale Portbelegung bleiben ungemessen.
- `web.local_asset_missing`: Verweise in HTML, CSS `url()` und Web-Manifest auf Bilder, Symbole, Schriften, die es nicht gibt. Wurzel wird je Ebene gesucht (public/, static/, Vite-Teilprojekte); Skripte und Stylesheets bleiben außen vor, weil sie oft erst im Build entstehen. `safe_by_default`. Gegen alle Web-Projekte unter /root geprüft: ein echter Befund, kein Fehlalarm.
- `web.i18n_target_has_children`: Element mit `data-i18n`/`data-brand-name`, das Kind-Elemente enthält — das Setzen des Textes löscht sie. Hinweis, weil ein Rückfalltext mit Auszeichnung absichtlich ersetzt werden darf.
- `web.legal_placeholder`: Pflichtseiten (erkannt an `<title>`/`<h1>`: Impressum, Datenschutz, AGB, Terms …) mit unausgefülltem `[Platzhalter]`, „Lorem ipsum" oder Entwurfsvermerk („Entwurf.", „Noch auszufüllen:"). Code, Script und Fußnoten bleiben still. `safe_by_default`.
- `sql.plpgsql_outside_block`: `exception when` außerhalb eines `$$`-Rumpfs in PostgreSQL-Projekten — Syntaxfehler, der in Testskripten wie ein erwarteter Fehler aussieht. Oracle-PL/SQL ohne PostgreSQL-Merkmal bleibt `unmeasured`. `safe_by_default`.
- `web.server_only_reaches_browser`: follows explicit server-only modules from HTML runtime entries; local imports, barrels, literal dynamic imports and worker URLs, with healthy/broken probes and an explicit partial-graph limitation.
- `web.textarea_draft_memory_only`: bounded advisory for editable React textareas held directly in `useState` without a matching visible Web Storage save/restore path. Includes isolated write, read, storage-key and comment mutations; indirect hooks and IndexedDB remain unmeasured and require real reload/lifecycle tests.
- `apple.swiftui_async_data_focus_write`: advisory for direct FocusState assignments after `await` in load/fetch/refresh methods. Flags data completions that can remove or steal focus after navigation; explicit synchronous return actions and data-only loading stay green. Cross-method flows and runtime focus are not measured.
- `apple.swiftui_invisible_focus_target`: advisory for directly focusable, transparent 1-pixel SwiftUI targets; visible buttons, non-focusable geometry and disabled focus stay green.
- `apple.release.scheme_test_action_empty`: advisory when a shared scheme builds a project with XCTest targets for testing but has no active reference to one in its TestAction. This checks the local scheme, not remote Xcode Cloud workflow actions or destinations.
- `apple.platform_conditional_type_used_unguarded`: ein Typ, der nur innerhalb von `#if os(...)` deklariert ist, wird in einem Mehrplattform-Target auf einer anderen Plattform sicher kompiliert benutzt (`Cannot find '…' in scope`). Unbekannte Bedingungen (DEBUG, canImport) bleiben still; Einzelplattform-Projekte sind `unmeasured`.
- `apple.package_resolved_not_committed`: Xcode-Projekt mit Remote-Swift-Paket ohne `Package.resolved` am Xcode-Pfad oder mit `.gitignore`-Ausschluss (`*.resolved`); Xcode Cloud bricht sonst ab.
- `i18n.catalog_key_parity`: Apple-`<lang>.lproj/*.strings`-Kataloge müssen je Datei dieselben Schlüssel tragen; Apple zeigt sonst still den rohen Schlüssel. Nur eine Sprache ist `unmeasured`, nicht bestanden.
- `web.search_selection_resets_category`: detects search result item selections that clear the search query without synchronizing the active category or tab state, causing the item to disappear immediately after selection.
- `godot.mobile_renderer_forward_plus`, `godot.mobile_orientation_mismatch`, `godot.ios_export_preset_missing_signing`: mobile renderer and export configuration checks for Godot.
- `python.compare_digest_unicode_password`: advisory check for password-like Python strings passed directly to `hmac`/`secrets.compare_digest`, which raises on non-ASCII input; includes healthy and broken Unicode probes.
- Explicit `ruttla update` command installs the current GitHub `main` revision in the active Python environment through pip; scans stay offline and source checkouts are not pulled or modified.
- `web.empty_catch_block`: detects empty JavaScript/TypeScript catch blocks that silently discard exceptions; advisory only because intentional best-effort catches can be valid.
- Package `ruttla` (console script, `python -m ruttla`); `master_gate.py` and `core.py` remain as shims.
- `--version`, `--explain ID`, `--list --format json|markdown`, `--format sarif`, `--sarif FILE`.
- SARIF 2.1.0 reporter; JSON report schema 1.1 (`schemas/report.schema.json`) with
  `blocking`, `blocking_findings`, `advisory_findings`, `coverage`, `tool_name`,
  `tool_version`, `platforms_without_pack`; agent header `SCHEMA/BLOCKING/ADVISORY/SKIPPED`,
  trailing `BLOCKING=` field, `SKIPPED` and `NO_PACK` lines.
- Profile name `.ruttla.toml` (legacy `.qualitygate.toml` still read), `config_version = 1`.
- Rule metadata (tags, references, lifecycle, `introduced_in`), public guideline mapping,
  generated `docs/RULES.md`.
- CI matrix, coverage floor, golden baseline, provenance guard, fuzz tests, benchmark.
- Baseline catalog: all 90 rules `introduced_in = 0.1.0` (see `tests/golden/check_ids.txt`).

### Changed
- `brand.*` ermittelt den Markennamen jetzt auch aus Xcode-Projekten (`INFOPLIST_KEY_CFBundleDisplayName`, wörtliches `PRODUCT_NAME`, `CFBundleDisplayName` in Info.plist); auf Apple-Projekten waren beide Checks bisher immer `unmeasured`. Entwicklerausgaben (`print`, `NSLog`, `logger.*`, …) und `@testable import` gelten nicht als Anzeigepfad.
- `i18n.orphan_catalog_keys` und `i18n.literal_in_markup` erkennen Apple-Stringskataloge (`*.lproj/*.strings`); `literal_in_markup` meldet SwiftUI-Literale (`Text`, `Button`, `Label`, `.navigationTitle`, …), die kein Katalogschlüssel sind. `Text(verbatim:)`, Interpolation, Kürzel und `#Preview` bleiben ausgenommen.
- `README.md` / `CHANGELOG.md` of the scanned project are measured (docs rules).
- `project.platform` now forces a pack on (additive); `dotnet` rejected there (no pack).
- Reported paths are always `/`-separated; output is UTF-8 on every OS.
- Rule guideline strings of `docs.*`, `media.*`, `python.*` point to `docs/GUIDELINES.md`.
- Broken stdout pipe exits 3 instead of a traceback with exit 1.

### Fixed
- `apple.swiftui_sensitive_text_blur`: resolve simple aliases by lexical block, declaration order and shadowing rather than file-wide names. Nine healthy/broken probes cover sibling views, local/parameter shadows, conditional bindings and protocol declarations; this remains a bounded advisory, not Swift type/dataflow analysis.
- `gate.pipe_swallows_exit_status`: distinguish argument-selection pipelines from filters on the gate output, including nested and wrapped command substitutions. Four healthy and six broken probes preserve detection of real status loss; this remains a bounded syntax check.
- `web.touch_target_too_small`: decorative pseudo-elements and line heights no longer count as control dimensions; mixed selectors still measure real controls.
- `web.legal_pages_missing`: documentation mentions and code comments cannot satisfy legal-page presence. This remains a source-presence heuristic.
- `gate.reads_from_gitignored_artifact`: direct browser-report and screenshot writes are outputs. HTTP reference URLs and exact Python `SelfTestCase` AST spans are data; actual reads beside them, including on the same line, remain findings. Healthy and isolated broken cases cover each boundary.
- Catalog metadata covers the localization guideline; the historical healthy Godot projection reflects the existing main scene without weakening broken cases.
- `apple.unguarded_module_import`: recognize QuartzCore and MetalKit as Apple system frameworks; healthy framework imports and an isolated unknown-module mutation are covered.
- `protocol.version_bump_without_fallback`: Swift enums now require their own explicit Codable/Decodable conformance (including same-file extensions). An unrelated decoder no longer flags UI enums or namespace enums; CodingKey enums are excluded. The fix advice now requires a decoding fallback and an unknown-value test instead of promising that an Unknown case alone changes synthesized decoding.
- Frozen golden projections now compare only historical rule IDs; additive checks no longer require rewriting the legacy baseline.
- Profile `exclude` globs were ignored by directory lookups (platform detection, apple packs).
- Oversize files were skipped silently (now `coverage.files_skipped`).
- Quadratic backtracking and wrong line numbers after comment blocks in
  `apple.mainactor_missing_on_observable`, `godot.balance_value_in_code`,
  `python.telegram_token_log_leak`, `protocol.*`, `rpi.no_restart_policy`,
  apple release pbxproj parsing and raspberry platform detection.

### Removed
- Private project names, a real bundle ID and a probable real Team ID from code and docs.

### Maintainer
- `autopush.sh` moved to `scripts/maintainer/` (not part of the contributor flow).

- Clean baseline plus this change: 636/636 self-test probes; 297 unit/contract tests (294 passed, three optional skips); strict full scan 14 PASS, 25 UNMEASURED, no blockers/advisories; generated catalogue current.
