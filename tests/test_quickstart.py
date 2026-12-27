"""Tests and counterfactual probes for scripts/quickstart_check.py (R5-6)."""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import quickstart_check as qc  # noqa: E402


def _copy_docs_tree(dst: Path) -> None:
    """Copy documentation files needed by quickstart_check into a temp repo."""
    (dst / "docs" / "integrations" / "templates").mkdir(parents=True)
    for rel in (
        "README.md",
        "README.de.md",
        "docs/integrations/github-actions.md",
        "docs/integrations/templates/ruttla-caller.yml",
    ):
        (dst / rel).write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")


def _real_cli_runner(*, selftest_rc: int = 0, env_log: list[dict[str, str]] | None = None):
    """Run real `python -m ruttla` for fast offline counterfactual tests."""
    src = str(REPO / "src")

    def run(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        if env_log is not None:
            env_log.append(dict(env))
        exe = Path(cmd[0]).name
        args = cmd[1:]
        if exe in ("ruttla", "ruttla.exe") and args == ["--self-test"]:
            return subprocess.CompletedProcess(cmd, selftest_rc, stdout="stub self-test\n", stderr="")
        if exe in ("ruttla", "ruttla.exe"):
            real_env = dict(env, PYTHONPATH=src)
            return subprocess.run(
                [sys.executable, "-m", "ruttla", *args],
                cwd=cwd, env=real_env, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30,
            )
        return subprocess.run(
            cmd, cwd=cwd, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30,
        )

    return run


class QuickstartCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="ruttla-qs-unit-")
        self.root = Path(self._tmp.name)
        _copy_docs_tree(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_reads_commands_profiles_and_ci_from_real_docs(self) -> None:
        cmds, profiles, ci = qc.load_readme_specs(REPO)
        self.assertTrue(any(src == "README.md" for src, _ in cmds))
        self.assertTrue(any(src == "README.de.md" for src, _ in cmds))
        self.assertEqual(len(profiles), 2)
        self.assertGreaterEqual(len(ci), 1)

    def test_real_docs_pass_against_real_cli_and_isolate_env(self) -> None:
        env_log: list[dict[str, str]] = []
        old_engine = os.environ.get("RUTTLA_ENGINE_BIN")
        os.environ["RUTTLA_ENGINE_BIN"] = "/nonexistent/engine"
        try:
            report = qc.run_quickstart(
                self.root,
                run_fn=_real_cli_runner(selftest_rc=0, env_log=env_log),
                skip_install=True,
            )
        finally:
            if old_engine is None:
                os.environ.pop("RUTTLA_ENGINE_BIN", None)
            else:
                os.environ["RUTTLA_ENGINE_BIN"] = old_engine
        self.assertGreaterEqual(report.commands_checked, 15)
        self.assertEqual(report.profiles_checked, 2)
        self.assertGreaterEqual(report.ci_commands_checked, 1)
        self.assertTrue(env_log)
        for recorded in env_log:
            self.assertNotIn("RUTTLA_ENGINE_BIN", recorded)
            self.assertNotEqual(recorded.get("HOME"), os.environ.get("HOME"))

    def test_invented_flag_in_quickstart_turns_red(self) -> None:
        readme = self.root / "README.md"
        text = readme.read_text(encoding="utf-8")
        readme.write_text(text.replace("ruttla path/to/project", "ruttla . --turbo\nruttla path/to/project"),
                          encoding="utf-8")
        with self.assertRaises(qc.DeviationError) as ctx:
            qc.run_quickstart(self.root, run_fn=_real_cli_runner(), skip_install=True)
        self.assertIn("--turbo", str(ctx.exception))

    def test_syntax_brackets_in_quickstart_turn_red(self) -> None:
        readme = self.root / "README.md"
        text = readme.read_text(encoding="utf-8")
        readme.write_text(text.replace("ruttla --list                          # rule catalog",
                                       "ruttla --list [--format json|markdown]"),
                          encoding="utf-8")
        with self.assertRaises(qc.DeviationError):
            qc.run_quickstart(self.root, run_fn=_real_cli_runner(), skip_install=True)

    def test_zero_commands_found_is_not_passed(self) -> None:
        readme = self.root / "README.md"
        readme.write_text("# Ruttla\n\n## 30-second start\n\nNo commands here.\n\n## Profile: `.ruttla.toml`\n\n```toml\nconfig_version = 1\n```\n",
                          encoding="utf-8")
        with self.assertRaises(qc.DeviationError):
            qc.run_quickstart(self.root, run_fn=_real_cli_runner(), skip_install=True)

    def test_invented_flag_in_ci_workflow_turns_red(self) -> None:
        gh = self.root / "docs" / "integrations" / "github-actions.md"
        text = gh.read_text(encoding="utf-8")
        gh.write_text(text.replace("--format agent", "--format agent --turbo"), encoding="utf-8")
        with self.assertRaises(qc.DeviationError) as ctx:
            qc.run_quickstart(self.root, run_fn=_real_cli_runner(), skip_install=True)
        self.assertIn("--turbo", str(ctx.exception))

    def test_tab_in_ci_yaml_turns_red(self) -> None:
        gh = self.root / "docs" / "integrations" / "github-actions.md"
        text = gh.read_text(encoding="utf-8")
        gh.write_text(text.replace("    runs-on:", "\truns-on:"), encoding="utf-8")
        with self.assertRaises(qc.DeviationError):
            qc.run_quickstart(self.root, run_fn=_real_cli_runner(), skip_install=True)

    def test_missing_engine_maps_to_exit_two_and_cleans_up(self) -> None:
        before = {p.name for p in Path(tempfile.gettempdir()).glob("ruttla-quickstart-*")}
        with self.assertRaises(qc.UnmeasuredError):
            qc.run_quickstart(self.root, run_fn=_real_cli_runner(selftest_rc=2), skip_install=True)
        after = {p.name for p in Path(tempfile.gettempdir()).glob("ruttla-quickstart-*")}
        self.assertEqual(before, after)

    def test_main_exit_codes_for_deviation_and_unmeasured(self) -> None:
        readme = self.root / "README.md"
        readme.write_text("# Empty\n", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(qc.main(["--root", str(self.root)]), 1)

        original = qc.run_quickstart
        def _unmeasured(*_args, **_kwargs):
            raise qc.UnmeasuredError("missing engine")
        qc.run_quickstart = _unmeasured
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(qc.main(["--root", str(REPO)]), 2)
        finally:
            qc.run_quickstart = original


if __name__ == "__main__":
    unittest.main()
