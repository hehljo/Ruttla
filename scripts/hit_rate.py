#!/usr/bin/env python3
"""Draw a reproducible sample of findings per rule for a hit-rate review (R4-1).

    python3 scripts/hit_rate.py scan REPOS.txt OUT.json [--jobs 3] [--check ID]
    python3 scripts/hit_rate.py sample OUT.json [--check ID] [--size 10] [--context 2]
    python3 scripts/hit_rate.py compare BEFORE.json AFTER.json [--check ID] [--size 10]

``REPOS.txt`` lists one directory per line. ``scan`` runs the CLI without a
finding limit and without touching the local statistics. ``sample`` drops
copies of the same source line (worktrees, vendored duplicates) and picks
round robin across repositories, so one loud project cannot fill the sample.
``compare`` lists what a changed rule lost and gained: lost findings need the
same reading as kept ones.

The output names private projects and quotes their source. Keep it out of the
repository; only the judged table in docs/audits/hit-rate.tsv is public.

Exit: 0 done · 2 nothing measured, or a repository could not be scanned.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ENGINE = REPO / "engine" / "target" / "release" / "ruttla-engine"
SEED = 41
TIMEOUT_S = 1200


def scan_one(root: str, stats_dir: str, checks: list[str]) -> dict:
    env = {**os.environ, "RUTTLA_STATS_DIR": stats_dir,
           "PYTHONPATH": str(REPO / "src")}
    if ENGINE.is_file():
        env.setdefault("RUTTLA_ENGINE_BIN", str(ENGINE))
    # The project profile applies: the review judges what a user really sees.
    command = [sys.executable, "-m", "ruttla", root, "--json", "--engine", "required",
               "--max-findings", "1000000", *(arg for c in checks for arg in ("--check", c))]
    try:
        done = subprocess.run(command, env=env, cwd=REPO, capture_output=True,
                              text=True, encoding="utf-8", timeout=TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired:
        return {"root": root, "error": f"timeout after {TIMEOUT_S} s"}
    if done.returncode not in (0, 1, 2):
        return {"root": root, "error": f"exit {done.returncode}: {(done.stderr or done.stdout)[-300:].strip()}"}
    report = json.loads(done.stdout)
    # --check runs a rule on any project; count only what a normal scan would report.
    active = {"universal", *report["platforms_detected"]}
    findings = [
        {"check": f["check_id"], "file": f["file"], "line": f["line"],
         "severity": f["severity"], "message": f["message"], "evidence": f["evidence"]}
        for result in report["results"] if result["platform"] in active
        for f in result["findings"]
    ]
    errors = [r["check_id"] for r in report["results"] if r["status"] == "error"]
    return {"root": root, "findings": findings, "check_errors": errors}


def cmd_scan(args: argparse.Namespace) -> int:
    roots = [line.strip().rstrip("/") for line in
             Path(args.repos).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not roots:
        print("no repositories listed", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as stats_dir, \
            concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(lambda root: scan_one(root, stats_dir, args.check or []), roots))
    Path(args.out).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    broken = [row for row in rows if "error" in row]
    for error, count in collections.Counter(row["error"] for row in broken).items():
        names = [row["root"] for row in broken if row["error"] == error]
        print(f"NOT MEASURED {count}x ({', '.join(names[:3])}): {error}", file=sys.stderr)
    for row in rows:
        for check in row.get("check_errors", ()):
            print(f"CHECK ERROR {check} in {row['root']}", file=sys.stderr)
    print(f"{len(rows) - len(broken)}/{len(rows)} repositories, "
          f"{sum(len(r.get('findings', ())) for r in rows)} findings")
    return 2 if broken else 0


def load(path: str) -> dict[str, dict[str, list[dict]]]:
    """check -> repository -> findings, copies of the same line dropped."""
    seen: set[tuple] = set()
    grouped: dict[str, dict[str, list[dict]]] = collections.defaultdict(
        lambda: collections.defaultdict(list))
    for row in json.loads(Path(path).read_text(encoding="utf-8")):
        for finding in row.get("findings", ()):
            name = Path(finding["file"] or "").name
            key = (finding["check"], name, finding["evidence"] or finding["line"],
                   finding["message"])
            if key in seen:
                continue
            seen.add(key)
            grouped[finding["check"]][row["root"]].append(finding)
    return grouped


def draw(per_repo: dict[str, list[dict]], size: int, seed: str) -> list[tuple[str, dict]]:
    rng = random.Random(seed)
    queues = [(root, rng.sample(items, len(items))) for root, items in sorted(per_repo.items())]
    rng.shuffle(queues)
    picked: list[tuple[str, dict]] = []
    while queues and len(picked) < size:
        for root, items in queues:
            if len(picked) < size:
                picked.append((root, items.pop()))
        queues = [(root, items) for root, items in queues if items]
    return picked


def show(root: str, finding: dict, context: int, said: set[str]) -> None:
    where = f"{root}/{finding['file']}" if finding["file"] else root
    message = finding["message"][:220]
    print(f"- {where}:{finding['line'] or ''} [{finding['severity']}]"
          + ("" if message in said else f" {message}"))
    said.add(message)
    line = finding["line"]
    path = Path(root) / (finding["file"] or "")
    if not line or not path.is_file():
        if finding["evidence"]:
            print(f"    | {finding['evidence'][:200]}")
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for number in range(max(1, line - context), min(len(lines), line + context) + 1):
        marker = ">" if number == line else " "
        print(f"   {marker}{number}: {lines[number - 1].strip()[:150]}")


def wanted(grouped: dict, checks: list[str] | None) -> list[str]:
    order = sorted(grouped, key=lambda c: -sum(map(len, grouped[c].values())))
    return [c for c in order if not checks or c in checks]


def cmd_sample(args: argparse.Namespace) -> int:
    grouped = load(args.scan)
    checks = wanted(grouped, args.check)
    for check in checks:
        per_repo = grouped[check]
        print(f"\n## {check} · {sum(map(len, per_repo.values()))} in {len(per_repo)} repositories")
        if args.list:
            continue
        said: set[str] = set()
        for root, finding in draw(per_repo, args.size, f"{SEED}:{check}"):
            show(root, finding, args.context, said)
    return 0 if checks else 2


def cmd_compare(args: argparse.Namespace) -> int:
    before, after = load(args.before), load(args.after)

    def keys(grouped: dict, check: str) -> dict[tuple, tuple[str, dict]]:
        return {(root, f["file"], f["evidence"] or f["line"], f["message"]): (root, f)
                for root, items in grouped.get(check, {}).items() for f in items}

    checks = args.check or sorted(set(before) | set(after))
    for check in checks:
        old, new = keys(before, check), keys(after, check)
        lost, gained = old.keys() - new.keys(), new.keys() - old.keys()
        if not lost and not gained:
            continue
        print(f"\n## {check} · {len(old)} -> {len(new)}, lost {len(lost)}, gained {len(gained)}")
        said: set[str] = set()
        for label, chosen, source in (("lost", lost, old), ("gained", gained, new)):
            per_repo: dict[str, list[dict]] = collections.defaultdict(list)
            for key in sorted(chosen, key=str):
                per_repo[source[key][0]].append(source[key][1])
            picked = draw(per_repo, args.size, f"{SEED}:{label}:{check}")
            if picked:
                print(f"### {label}")
            for root, finding in picked:
                show(root, finding, args.context, said)
    return 0 if checks else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan")
    scan.add_argument("repos")
    scan.add_argument("out")
    scan.add_argument("--jobs", type=int, default=3)
    scan.add_argument("--check", action="append")
    scan.set_defaults(run=cmd_scan)
    sample = commands.add_parser("sample")
    sample.add_argument("scan")
    sample.add_argument("--list", action="store_true", help="only the counts per rule")
    sample.set_defaults(run=cmd_sample)
    compare = commands.add_parser("compare")
    compare.add_argument("before")
    compare.add_argument("after")
    compare.set_defaults(run=cmd_compare)
    for command in (sample, compare):
        command.add_argument("--check", action="append")
        command.add_argument("--size", type=int, default=10)
        command.add_argument("--context", type=int, default=2)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
