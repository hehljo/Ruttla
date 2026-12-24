# ADR-0012 — Freeze the rule format as `ruttla-rule/1`

## Status
Accepted — 2026-12-24 (R2-4), implemented the same day.

## Context
- Before this decision, all 40 bundled declarative rules said `format = "ruttla-rule/0"`. "0" promises nothing, but
  1.0 freezes public contracts (ADR-0007), and hub packages and project rules are written
  by others.
- Three places compare the string for equality: the Rust parser (`engine/src/rules.rs`), the
  Python loader (`declarative.py`) and the hub check (`hub.py`).
- Published hub packages are signed and pinned by hash. Their rule text cannot be rewritten.
- The parser rejects unknown keys. That is right (a typo never passes as green), but it also
  means that an added optional key breaks older engines. It has happened once inside
  `/0`: `[scope] file_names`.

## Decision
1. **`ruttla-rule/1` is `/0` as it stands today, under a new name.** Same keys, defaults and
   meaning, `file_names` included. No key is added, renamed or removed at this step.
2. **1.x reads both names, with identical behaviour.** `/0` is deprecated: accepted without a
   finding in scans, reported as a hint by `ruttla rule test`. Removal not before 2.0.
3. **New rules use `/1`.** The bundled rules and `scripts/port_rule.py` switch; new hub
   submissions must use `/1`. Packages already published stay untouched.
4. **A published format is closed.** A new key, a new enum value or a changed default needs
   `ruttla-rule/2`, read alongside `/1`. Clearer error texts and faster execution do not.
5. **An unknown version is rejected** with exit 3, naming the file, its version and the versions
   this engine reads. It is never skipped and never green.
6. **One list of readable versions per language**, and a test that both are equal.

## Alternatives
- *Keep `/0` and declare it stable:* no migration, but the name contradicts the promise.
- *Allow optional keys within `/1`:* fewer versions, but an older engine must then either reject
  the rule (as now) or ignore the key and measure something else. The second is a silent error.
- *Clean up keys in the same step* (e.g. two places for `guideline`): turns a rename into
  a migration for rule authors, with no gain for users.
- *Drop `/0` at once:* breaks signed hub packages.

## Consequences
- Each format extension costs a version. That is intended: extensions become rare and batched.
- A rule in a future `/2` stops an older Ruttla with exit 3 until it is updated.
- The pattern language is part of the contract: a major update of the `regex` crate needs the
  corpus comparison (`scripts/engine_diff.py`) before release.

## Validation
- `ruttla-engine selftest` green for all bundled rules under `/1`.
- One rule as `/0` and as `/1`: identical findings. `/2` and a missing `format`: exit 3.
- `schemas/rule-1.schema.json` describes every key; a test compares it with the Rust parser.
- Golden rule using every key; a new key without a new version turns the test red.

## Resolved question
Point 5 stops the whole scan because of one unreadable rule, also when it comes from a hub
package. The alternative, only that rule *not measured*, was rejected: exit 3 is the behaviour
of every other invalid rule.
