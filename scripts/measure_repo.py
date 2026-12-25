#!/usr/bin/env python3
"""Time full CLI scans of real directories on a quiet machine (R3-5).

    python3 scripts/measure_repo.py SMALL LARGE [--runs 5] [--wait 900] [--json out.json]

Needs a release build of the engine. One warm-up run per directory is thrown
away, then ``--runs`` counted runs; reported are the medians of wall time, CPU
time (Python plus engine) and peak RSS. A run only counts while other
processes used less than ``--max-foreign`` cores on average.

Exit: 0 measured · 2 not measured (no quiet machine, no /proc/stat) · 3 broken run.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ENGINE = REPO / "engine" / "target" / "release" / "ruttla-engine"
QUIET_SAMPLE_S = 3.0


def busy_seconds() -> float:
    """CPU seconds all cores spent working since boot (Linux)."""
    fields = Path("/proc/stat").read_text(encoding="ascii").split("\n", 1)[0].split()[1:]
    user, nice, system, _idle, _iowait, irq, softirq, steal = (int(f) for f in fields[:8])
    return (user + nice + system + irq + softirq + steal) / os.sysconf("SC_CLK_TCK")


def foreign_cores() -> float:
    before, start = busy_seconds(), time.monotonic()
    time.sleep(QUIET_SAMPLE_S)
    return (busy_seconds() - before) / (time.monotonic() - start)


def scan(root: Path, env: dict[str, str]) -> dict:
    with tempfile.TemporaryFile() as out:
        before, start = busy_seconds(), time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-m", "ruttla", str(root), "--json", "--engine", "required"],
            stdout=out, stderr=subprocess.DEVNULL, env=env, cwd=REPO)
        _, status, usage = os.wait4(proc.pid, 0)
        wall = time.monotonic() - start
        busy = busy_seconds() - before
        proc.returncode = os.waitstatus_to_exitcode(status)
        if proc.returncode not in (0, 1, 2):
            raise RuntimeError(f"ruttla exited {proc.returncode} for {root}")
        out.seek(0)
        report = json.load(out)
    cpu = usage.ru_utime + usage.ru_stime
    return {
        "wall_s": wall, "cpu_s": cpu, "rss_mb": usage.ru_maxrss / 1024,
        "foreign_cores": max(0.0, busy - cpu) / wall,
        "files": report["files_scanned"], "checks": report["checks"],
    }


def measure(root: Path, env: dict[str, str], runs: int, max_foreign: float,
            deadline: float) -> dict | None:
    scan(root, env)  # warm-up: page cache, bytecode
    kept: list[dict] = []
    discarded = 0
    while len(kept) < runs:
        if time.monotonic() > deadline:
            return None
        if foreign_cores() > max_foreign:
            continue
        result = scan(root, env)
        if result["foreign_cores"] > max_foreign:
            discarded += 1
            continue
        kept.append(result)
    walls = [r["wall_s"] for r in kept]
    return {
        "files": kept[0]["files"], "checks": kept[0]["checks"], "runs": runs,
        "discarded": discarded,
        "wall_s": round(statistics.median(walls), 2),
        "wall_min_s": round(min(walls), 2), "wall_max_s": round(max(walls), 2),
        "cpu_s": round(statistics.median(r["cpu_s"] for r in kept), 2),
        "rss_mb": round(statistics.median(r["rss_mb"] for r in kept)),
        "foreign_cores_max": round(max(r["foreign_cores"] for r in kept), 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("roots", nargs="+", type=Path)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--max-foreign", type=float, default=0.4, help="cores used by others")
    ap.add_argument("--wait", type=float, default=900, help="seconds to wait for quiet, total")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    if args.runs < 1 or not all(root.is_dir() for root in args.roots):
        ap.error("needs --runs >= 1 and existing directories")
    if not Path("/proc/stat").exists():
        print("UNMEASURED: no /proc/stat on this system")
        return 2
    if not ENGINE.is_file():
        print("UNMEASURED: build the engine first (cargo build --release)")
        return 2
    deadline = time.monotonic() + args.wait
    with tempfile.TemporaryDirectory() as stats:  # keep scans out of the user's statistics
        env = {**os.environ, "PYTHONPATH": str(REPO / "src"),
               "RUTTLA_ENGINE_BIN": str(ENGINE), "RUTTLA_STATS_DIR": stats}
        results = []
        for root in args.roots:
            try:
                result = measure(root.resolve(), env, args.runs, args.max_foreign, deadline)
            except RuntimeError as exc:
                print(f"BROKEN: {exc}")
                return 3
            if result is None:
                print(f"UNMEASURED: machine not quiet within {args.wait:.0f} s")
                return 2
            results.append(result)
            print(f"{root.name}: {result['files']} files, median {result['wall_s']} s "
                  f"({result['wall_min_s']}-{result['wall_max_s']}), CPU {result['cpu_s']} s, "
                  f"peak RSS {result['rss_mb']} MB, {result['runs']} runs, "
                  f"{result['discarded']} discarded", flush=True)
    print(f"{platform.machine()}, {os.cpu_count()} CPUs, python {platform.python_version()}")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
