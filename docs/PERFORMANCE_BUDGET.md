# PERFORMANCE BUDGET

## Why

Das Tool soll nach jedem Agent-Arbeitsblock oder in Pre-Commit/CI laufen können. Latenz ist Produktqualität.

## Initial Targets — validate before enforcing

Auf einem normalen GitHub-hosted Linux Runner:

| Scenario | Target |
|---|---:|
| CLI startup / list | < 0.5 s |
| 1k files / 10 MB universal | < 2 s |
| 10k files / 100 MB universal | < 10 s |
| peak RSS at 10k/100 MB | < 512 MB |

Diese Zahlen sind Startbudgets, keine Behauptung über den aktuellen Stand. P03 misst die echte Baseline und passt das Budget per ADR an, falls unrealistisch.

## Instrumentation

Optionaler Maintainer-Benchmark-Modus soll messen:
- discovery time
- platform detection time
- time per check
- total time
- files / bytes examined
- skipped files / bytes
- max RSS, wenn portabel messbar

## Optimization Order

1. messen
2. Hotspots identifizieren
3. gemeinsame Indizes/Parsing-Caches erwägen
4. Regex/IO optimieren
5. Parallelisierung erst nach Determinismus-/Overhead-Analyse

Kein Rust-/Native-Rewrite ohne belegtes Problem.

## Measured baseline — 2026-09-24 (P03-T006)

Container: Linux, 4 CPUs, Python 3.11 (not a GitHub runner). `scripts/benchmark.py`.

| Scenario | Result | Target |
|---|---:|---:|
| CLI startup (`--list`) | 0.09 s | < 0.5 s ✅ |
| 1k files / 0.4 MB, all packs | 1.3 s | < 2 s ✅ |
| 10k files / 3.9 MB, inventory + universal rules | 5.3 s | < 10 s ✅ |
| 10k files / 3.9 MB, all 78 applicable rules | 11.8 s | — |
| 10k files / 69 MB (commented sources), all rules, **before fix** | 277 s, peak RSS 300 MB | < 10 s ❌ |

Root cause of the 277 s: MULTILINE `^\s*` patterns backtracking over stripped
comment blocks (one rule: 98 s). Fixed and guarded by `tests/test_performance.py`.
**Open (P03-T007):** re-run the 100 MB budget after the fix and profile the
remaining top rules before accepting or changing the targets via ADR.

## Measured on real projects — 2026-12-26 (R3-5)

Machine: cloud VM, aarch64 (Neoverse-N1), 4 vCPUs, 23 GB RAM, Linux 6.17, Python 3.12.3 (not a
GitHub runner). Ruttla at `3867be1`, release build of the engine, `--engine required`.
`scripts/measure_repo.py SMALL LARGE`: one warm-up run, then the median of 5 runs. A run counted
only while other processes used less than 0.4 cores on average (highest counted: 0.30); 10 runs
were discarded.

| Project | Files scanned | Wall, median (min–max) | CPU | Peak RSS |
|---|---:|---:|---:|---:|
| one text file (fixed cost) | 1 | 0.28 s (0.28–0.29) | 0.26 s | 28 MB |
| small (web) | 80 | 5.36 s (5.34–5.37) | 5.63 s | 36 MB |
| large (Godot, Python), 26× the files | 2,072 | 14.19 s (14.15–14.27) | 14.61 s | 74 MB |

- Time does not follow the file count: 26× the files take 2.6× the time.
- The small project missed the "1k files < 2 s" start budget with 80 files. Cause and fix below.
- Memory is far below the 512 MB budget. The synthetic 100 MB budget (P03-T007) was not re-run.

`tests/test_performance.py` does not use a clock: it rejects the two backtracking shapes of
`python.regex_quadratic_line_start` in every pattern written as a literal under `src/ruttla`.

### Comment stripping cached (2026-12-26)

A profile of the small project showed `discovery.strip_comments` taking 9.2 s of 11.3 s (under the
profiler): 1,135 calls for 80 files, because every check stripped every file again. That was the
shared step behind the checks at roughly 0.4 s each. It is now cached for the duration of a run.
Same machine and script, before and after measured back to back:

| Project | Wall before → after | CPU before → after | Peak RSS before → after |
|---|---:|---:|---:|
| small (80 files) | 5.38 s → 1.70 s | 5.66 s → 1.98 s | 36 → 36 MB |
| large (2,072 files) | 14.22 s → 6.45 s | 14.66 s → 6.90 s | 73 → 75 MB |

The JSON reports of both projects are identical before and after. Targets stay unchanged.
