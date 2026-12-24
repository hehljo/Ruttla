# Public contracts (source of truth, English)

Versioning policy: ADR-0007. Tool = SemVer; report schema = major.minor
(fields only added within a major); config = `config_version` integer; rules =
stable ID + `introduced_in` / lifecycle.

| Surface | Contract | Breaking change needs |
|---|---|---|
| Exit codes | 0 measured & no blocking finding · 1 blocking finding · 2 nothing measured · 3 runner/input/config/plugin error | major |
| Check IDs | stable, `<namespace>.<rule>`; frozen list `tests/golden/check_ids.txt` | deprecation cycle, major for removal |
| CLI flags | `--format text|agent|json|sarif|markdown` (`markdown` only with `--list`), `--json`, `--sarif`, `--platform`, `--check`, `--config`, `--trusted-ref`, `--strict`, `--allow-network`, `--changed-only`, `--max-findings`, `--lifecycle`, `--list`, `--explain`, `--self-test`, `--engine`, `--export-self-tests`, `--verbose`, `--no-color`, `--version`; subcommands `update`, `hub`, `stats`, `badge`, `baseline`, `triage`, `guard`, `rule`. Frozen in `tests/golden/cli_contract.json` | major |
| Profile | `.ruttla.toml` (alias `.qualitygate.toml`), unknown keys are errors; see “Profile”. Frozen in `tests/golden/profile_contract.json` | config_version bump |
| JSON report | `schemas/report.schema.json`, `schema_version` 1.1; consumers ignore unknown fields; `tool` stays `master_quality_gate` for 1.x (deprecated, removal not before 2.0), `tool_name` = `ruttla`. Example: `tests/golden/json_report.json` | schema major |
| Agent format | tab-separated; new header keys and trailing fields are only appended; every field is one line; see “Agent format” | schema major |
| SARIF | 2.1.0, `ruleId` = check ID, every result has a location, `partialFingerprints["ruttla/v1"]`. Example: `tests/golden/sarif_report.json` | major |
| Rule format | `ruttla-rule/1`, `schemas/rule-1.schema.json`; reference: `docs/RULE_FORMAT.md`. A published format is closed; an unknown version is rejected with exit 3; see “Rule format”. Example: `tests/golden/rule_format_1.toml` | new format name, old one stays readable for the major |
| Self-test export | `--export-self-tests DIR`, `ruttla-selftests/1`, `schemas/selftests.schema.json`; see “Self-test export” | new schema name |
| Stats export | `ruttla stats export`, `ruttla-stats/1`; fields are only appended; see “Stats export”. Example: `tests/golden/stats_export.json` | new format name |
| Baseline | `.ruttla/baseline.toml`, `ruttla-baseline/1`; see “Baseline”. Frozen in `tests/golden/baseline.toml` | new schema name, old one stays readable for the major |
| Engine version | `ruttla-engine --version` prints `ruttla-engine X.Y.Z`; the package runs only an engine of its own major version, otherwise exit 3 | major |
| Encoding | all output UTF-8 on every OS; paths `/`-separated, relative to the scan root | major |

Not frozen yet, may still change within 1.x: `ruttla-hub-package/0`,
`ruttla-hub-index/0`, `ruttla-hub-lock/0` and `ruttla-rulekit/0`
(`ruttla rule test --format json`).

## Profile (`.ruttla.toml`)

`.qualitygate.toml` is a deprecated alias with identical meaning; it is read for
all of 1.x, removal not before 2.0. Both files at once are an error. An unknown
table, key or value type ends the run with exit 3 (`invalid_config`) before any
scan — nothing is ignored silently.

| Key | Value |
|---|---|
| `config_version` | integer, supported: `1`. Optional; a missing version means 1 |
| `gate.strict` | boolean; every finding blocks |
| `gate.exclude_dirs` | list of directory names |
| `gate.exclude` | list of globs, relative to the scan root |
| `gate.max_file_bytes` | positive integer |
| `project.name` | string; brand name when `[brand]` names none |
| `project.platform` | platform with a rule pack, added to detection |
| `brand.name` | string |
| `brand.names` | list of strings |
| `brand.source` | path, optionally `path:symbol` |
| `brand.sources` | list of globs |
| `severity` | table: check ID or `prefix*` → `error`, `warning`, `info`, `off`; the longest match wins |

A `[severity]` key that matches no rule is an error too: a typo in `off` or
`error` would otherwise have no effect. It also occurs when a profile names a
rule newer than the installed Ruttla. IDs under `hub.` are exempt, because those
rules exist only while their package is installed.

## Baseline (`.ruttla/baseline.toml`)

Accepted findings, written by `ruttla baseline`. The file needs
`schema = "ruttla-baseline/1"` and holds `[[accepted]]` tables. Every key is
required, unknown keys are errors (exit 3).

| Key | Value |
|---|---|
| `fingerprint` | the finding's identity, same value as SARIF `partialFingerprints["ruttla/v1"]` |
| `check` | check ID (informative) |
| `file` | path relative to the scan root, empty for project-level findings (informative) |
| `count` | integer ≥ 1: how many identical findings are accepted |
| `reason` | non-empty text |
| `added` | TOML date |
| `expires` | TOML date, at most 366 days after `added`; afterwards the finding counts again |

## Rule format

`ruttla-rule/1` is the current format (ADR-0012). `ruttla-rule/0` has the same
keys, defaults and meaning under the old name. It is deprecated: 1.x reads it,
`ruttla rule test` prints a hint, removal not before 2.0. New hub submissions
need `/1`; published packages keep their text, because hash and signature cover it.

A new key, a new enum value or a changed default needs a new format version.
Clearer error texts and faster execution do not. The pattern syntax of the Rust
`regex` crate is part of the contract.

A rule with a missing or unknown version, from any source, ends the run with
exit 3 and names the file, its version and the readable versions. It is never
skipped, because a skipped rule would look like a passed one.

## Self-test export

`ruttla --export-self-tests DIR` writes one JSON file per check (`CHECK_ID.json`)
and `index.json` with the number of probes. A probe holds `name`, `files` (path →
content), `expect` and `expect_finding_contains`. `expect_findings` of a
declarative rule is not exported; the rule file keeps it.

## Stats export

`ruttla stats export` writes `ruttla-stats.json` (contract), `ruttla-stats.md`
(for people, no contract) and `ruttla-stats-badge.json` (shields.io endpoint
schema 1; the message text may change). It contains no paths, no repository
names and no source text. Ignore fields you do not know.

| Field | Value |
|---|---|
| `format` | `ruttla-stats/1` |
| `generated`, `since`, `enabled_at` | UTC time `YYYY-MM-DDTHH:MM:SSZ`; `since` is null for `--period all` |
| `period_days` | 7, 30, 90 or null for `all` |
| `enabled` | boolean; recording is on |
| `scans_by_period` | scans per period `7`, `30`, `90`, `all` |
| `totals`, `local`, `ci` | sums for the period; all runs, runs outside CI, runs in CI |
| `open_fingerprints` | findings open now, independent of the period |
| `by_project`, `by_platform`, `by_error_class`, `by_rule` | lists; `project` is a random local ID, the others carry `name` |
| `lifetime` | distinct problems over all recorded runs |
| `top` | number of rows the text output shows; the lists here are complete |
| `notes` | explanations for people, no contract |

Counters: `scans`, `files_scanned`, `checks_run`, `projects`, `crashed_scans`,
`measured_runs` (runs in which the rule passed or failed), `error`, `warning`,
`info`, `findings` (their sum), `blocking`. Life cycle of a finding: `new`,
`persisting`, `reappeared`, `fixed`, `indeterminate` (rule or file was not
measured in this run). In `lifetime`: `days`, `projects_with_findings`,
`rules_with_findings`, `found`, `open`, `regressions`, `scans_blocking`,
`found_by_period`, `fixed_percent` (null without findings).

## Agent format

The first line of a scan is the header: space-separated `KEY=value` pairs
starting with `VERDICT`. Every other line is one tab-separated record:

| Record | Fields after the record name |
|---|---|
| `INVENTORY` | `git_ignore` · text |
| `ERROR` / `WARNING` / `INFO` | check ID · `file:line` (`-:0` without a file) · message · `FIX: …` · `BLOCKING=true` or `BLOCKING=false` |
| `UNMEASURED` / `CRASH` | check ID · reason |
| `TRUNCATED` | check ID · number of findings not shown |
| `SKIPPED` | file · reason · bytes |
| `BROKEN_LINK` | file · text |
| `NO_PACK` | platform · text |
| `NEXT_ACTION` | text |
| `BASELINE` | text; only with a baseline file, after `NEXT_ACTION` |
| `RUNNER_ERROR` / `RUNNER_UNMEASURED` | state ID · message; the only line, no header |

Ignore records you do not know: new ones may be added.

## Blocking model

A finding blocks (`blocking: true`, decides exit 1) iff its check FAILED and
- `--strict` / `gate.strict`: always; else
- severity `error` **and** (a profile is present **or** the rule is `safe_by_default`).

Proven equivalent to the pre-0.1 exit logic (tests/test_contracts.py).

## Finding severity

Every finding carries its own severity. A rule's default severity is the value
a rule gives its findings, not an override: a rule may grade single findings
lower (e.g. test files) or higher than its default, and that grade reaches the
report and the blocking model unchanged. Such a rule says so in its `severity_note`
(`--explain`, `docs/RULES.md`).

Only an explicit `[severity]` entry in the profile (exact ID or `prefix*`)
replaces it, for all findings of the rule. One exception: an `info` finding is a
hint and is raised only by `error`, not by `warning`. `off` removes the rule.

| Finding | no entry | `info` | `warning` | `error` |
|---|---|---|---|---|
| `info` | info | info | info | error |
| `warning` | warning | info | warning | error |
| `error` | error | info | warning | error |

Single definition: `ruttla.engine.finding_severity`; the table is tested cell by
cell (tests/test_finding_severity.py).

## Coverage diagnostics

`coverage.files_skipped` lists files above `gate.max_file_bytes`;
`platforms_without_pack` lists detected platforms without rules (e.g. `unity`).
Agent format: `SKIPPED` and `NO_PACK` lines.

## Project runtime proof inputs (`.ruttla-contracts.json`, version 1)

The optional `proofs` array binds self-reported test results to source hashes.
Each proof has a unique `id`, project-relative `receipt` and nonempty
`required_cases`. Sources use one or more additive selectors:

- `sources`: the original nonempty list of exact paths. Still supported without
  Git, including ignored inputs. Every listed file must exist and be readable.
- `source_globs`: nonempty project-relative patterns. On **every** snapshot,
  derive tracked plus untracked, nonignored files using local
  `git ls-files --cached --others --exclude-standard -z`. Tracked files win
  over ignore rules. Deleted tracked paths leave the derived set.
- `include_ignored_globs`: explicit opt-in patterns for generated inputs such
  as `build/qa/report*.json`. These select ordinary files **and** ignored
  untracked files. This is needed only when existing evidence intentionally
  binds generated reports; it does not opt the whole project out of Git-ignore.
- `exclude_globs`: optional patterns applied to both derived selectors.
  They never remove an explicitly required `sources` entry.

Example (the receipt lies outside the selected directories):

```json
{
  "version": 1,
  "proofs": [{
    "id": "layout",
    "receipt": ".layout-evidence.json",
    "source_globs": ["src/**", "assets/**", "tests/**", "tools/test_layout.py"],
    "exclude_globs": ["assets/previews/**"],
    "required_cases": ["mobile", "desktop"]
  }]
}
```

Patterns are anchored at the contract's directory, `/`-separated and
case-sensitive on every platform. `*`, `?`, `[abc]` and `[!abc]` match within
one segment; a whole `**` segment matches zero or more segments. Thus
`src/**/*.py` includes `src/a.py` and `src/nested/a.py`, while `src/*.py`
only includes the former. Dotfiles follow the same rules. Absolute paths,
parent traversal, backslashes, drive prefixes and partial `**` segments are
invalid. Paths and symlinks must remain inside the project. Submodule contents
are not recursively inventoried. Git calls disable fsmonitor and inherited
`GIT_*` overrides; they do not execute target hooks, filters or code or use
the network. Missing Git or an unreadable/non-Git working tree is invalid
for patterns; exact-list contracts do not acquire a Git dependency.

The result is a sorted, deduplicated union; `.ruttla-contracts.json` is always
hashed too. No match for one pattern is allowed (e.g. a not-yet-created
generated report), but **zero selected source files overall is invalid**.
Require particular generated results in the project's runner and bind their
case IDs through `required_cases`; a glob does not assert file existence.
The receipt cannot select itself. New files, edits, removals and changed
requirements invalidate earlier receipts. `write_receipt` re-resolves the set
and rejects changes during a test run. Existing version-1 list contracts and
receipt hashes retain their format; migrating the contract invalidates old
receipts intentionally. This additive format change needs no version bump.

`quality.contract_runtime_evidence` distinguishes:

| Situation | Result / CLI exit |
|---|---|
| Current, complete receipt | PASS / 0 |
| Missing/stale/failed receipt or failed required case | FAIL / 1 |
| Missing exact input, empty derived set, unavailable Git, unsafe/unreadable input | ERROR / 3 (invalid; fix inputs and measure again) |
| No proof contract | UNMEASURED / 2 when nothing else is measured |

Existing malformed-schema handling remains a contract finding (FAIL / 1).
Normal scan exit policy still combines all selected checks. Diagnostics name
the invalid input and repair direction without a CLI traceback. The Python API
raises `ContractInputError` (a compatible subclass of `ContractError`) for
unmeasurable inputs. A project runner must catch it at its own process boundary
and print the message/exit 3; a library cannot suppress an arbitrary caller's
uncaught exceptions. Ruttla never launches that runner. Receipts establish
freshness and declared completeness, not execution authenticity, human review
or device acceptance.

Avoid hand-maintained lists for growing source trees: directory patterns
derive membership from the real working tree. Use exact lists only when each
path is intentionally mandatory. No generic warning is emitted for unlisted
siblings of exact sources: those siblings may be unrelated outputs or fixtures;
inferring their proof scope would create false positives.

References: [Git ls-files](https://git-scm.com/docs/git-ls-files),
[Python fnmatchcase](https://docs.python.org/3/library/fnmatch.html#fnmatch.fnmatchcase).
