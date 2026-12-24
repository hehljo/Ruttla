"""Environment gate of the Rust engine (P11-T001): both directions.

A missing or too old toolchain is *not measured* — never green — and in CI
(``--require``) it fails. The decision logic is imported, not rebuilt.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _support import REPO

_spec = importlib.util.spec_from_file_location("engine_gate", REPO / "scripts" / "engine_gate.py")
engine_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(engine_gate)


class ToolchainState(unittest.TestCase):
    def test_missing_toolchain_is_not_measured(self) -> None:
        code, why = engine_gate.toolchain_state(None, (1, 85))
        self.assertEqual(code, engine_gate.EXIT_UNMEASURED)
        self.assertIn("rustup", why)

    def test_older_than_msrv_is_not_measured(self) -> None:
        code, why = engine_gate.toolchain_state("rustc 1.84.1 (e71f9a9a9 2025-01-27)", (1, 85))
        self.assertEqual(code, engine_gate.EXIT_UNMEASURED)
        self.assertIn("älter", why)

    def test_msrv_and_newer_pass(self) -> None:
        for out in ("rustc 1.85.0 (4d91de4e4 2025-02-17)", "rustc 1.99.0 (b940084d7 2026-09-28)"):
            self.assertEqual(engine_gate.toolchain_state(out, (1, 85))[0], engine_gate.EXIT_OK, out)

    def test_unreadable_version_is_not_measured(self) -> None:
        self.assertEqual(engine_gate.toolchain_state("garbage", (1, 85))[0],
                         engine_gate.EXIT_UNMEASURED)

    def test_msrv_is_read_from_cargo_toml(self) -> None:
        self.assertGreaterEqual(engine_gate.msrv(), (1, 85))

    def test_zero_tests_counted_as_zero(self) -> None:
        self.assertEqual(engine_gate.count_tests("running 0 tests\n"), (0, 0))
        out = ("test result: ok. 2 passed; 0 failed; 0 ignored\n"
               "test result: FAILED. 1 passed; 1 failed; 0 ignored\n")
        self.assertEqual(engine_gate.count_tests(out), (3, 1))


class VersionPair(unittest.TestCase):
    """__version__ and engine/Cargo.toml carry the same X.Y.Z (R3-3)."""

    def _state(self, package: str, engine: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as tmp:
            init, cargo = Path(tmp) / "__init__.py", Path(tmp) / "Cargo.toml"
            init.write_text(package, encoding="utf-8")
            cargo.write_text(f'[package]\nname = "x"\n{engine}\n[dependencies]\n'
                             'serde = { version = "9.9.9" }\n', encoding="utf-8")
            return engine_gate.version_state(init, cargo)

    def test_repository_is_in_step(self) -> None:
        code, why = engine_gate.version_state()
        self.assertEqual(code, engine_gate.EXIT_OK, why)

    def test_same_release_passes_with_and_without_prerelease(self) -> None:
        for package, engine in (("1.2.3", "1.2.3"), ("1.2.3.dev0", "1.2.3"),
                                ("1.2.3rc1", "1.2.3-rc.1")):
            code, why = self._state(f'__version__ = "{package}"\n', f'version = "{engine}"')
            self.assertEqual(code, engine_gate.EXIT_OK, why)

    def test_any_differing_part_fails(self) -> None:
        for engine in ("2.2.3", "1.3.3", "1.2.4", "1.2.30"):
            code, why = self._state('__version__ = "1.2.3"\n', f'version = "{engine}"')
            self.assertEqual(code, engine_gate.EXIT_FAILED, why)
            self.assertIn("weichen ab", why)

    def test_unreadable_version_fails(self) -> None:
        for package, engine in (("", 'version = "1.2.3"'), ('__version__ = "1.2.3"\n', "")):
            code, why = self._state(package, engine)
            self.assertEqual(code, engine_gate.EXIT_FAILED, why)
            self.assertIn("nicht lesbar", why)

    def test_mismatch_is_red_even_without_toolchain(self) -> None:
        out = io.StringIO()
        with mock.patch.object(engine_gate, "version_state", return_value=(1, "weichen ab")), \
                mock.patch.object(engine_gate, "_rustc_output", return_value=None), \
                contextlib.redirect_stdout(out):
            self.assertEqual(engine_gate.main([]), engine_gate.EXIT_FAILED)
        self.assertIn("DURCHGEFALLEN: weichen ab", out.getvalue())


class SpaceAndCleanup(unittest.TestCase):
    def test_space_limit_both_directions(self) -> None:
        here = [REPO]
        self.assertEqual(engine_gate.space_state(here, 0)[0], engine_gate.EXIT_OK)
        code, why = engine_gate.space_state(here, 10 ** 9)
        self.assertEqual(code, engine_gate.EXIT_UNMEASURED)
        self.assertIn("zu wenig Platz", why)

    def _main(self, *args: str) -> int:
        def forbidden() -> tuple[int, str]:
            self.fail("Schritt lief trotz Platzmangel")

        with mock.patch.object(engine_gate, "toolchain_state", return_value=(0, "ok")), \
                mock.patch.object(engine_gate, "_rustc_output", return_value=""), \
                mock.patch.object(engine_gate, "run_cargo_tests", forbidden), \
                contextlib.redirect_stdout(io.StringIO()):
            return engine_gate.main(["--min-free-gb", "1e9", *args])

    def test_low_space_stops_before_the_build(self) -> None:
        self.assertEqual(self._main(), engine_gate.EXIT_UNMEASURED)
        self.assertEqual(self._main("--require"), engine_gate.EXIT_FAILED)

    def test_work_folder_is_removed_after_success_failure_and_timeout(self) -> None:
        seen: list[Path] = []

        def fake(outcome):
            def run(cmd, **_):
                seen.append(Path(cmd[-1]))
                (seen[-1] / "rest.txt").write_text("x", encoding="utf-8")
                if outcome is None:
                    raise subprocess.TimeoutExpired(cmd, 1)
                return subprocess.CompletedProcess(cmd, outcome)
            return run

        for outcome, want in ((0, 0), (1, 1), (2, 1), (None, 1)):
            with self.subTest(outcome=outcome), \
                    mock.patch.object(engine_gate.subprocess, "run", fake(outcome)):
                self.assertEqual(engine_gate.run_corpus_diff()[0], want)
                self.assertFalse(seen[-1].exists())
        self.assertEqual(len(seen), 4)


class GateWithoutToolchain(unittest.TestCase):
    """End to end: an empty PATH hides cargo/rustc."""

    def _run(self, *extra: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ, PATH="")
        return subprocess.run([sys.executable, str(REPO / "scripts" / "engine_gate.py"), *extra],
                              capture_output=True, text=True, env=env, timeout=60)

    def test_not_measured_without_toolchain(self) -> None:
        proc = self._run()
        self.assertEqual(proc.returncode, engine_gate.EXIT_UNMEASURED, proc.stdout + proc.stderr)
        self.assertIn("NICHT GEMESSEN", proc.stdout)

    def test_require_turns_missing_toolchain_into_failure(self) -> None:
        proc = self._run("--require")
        self.assertEqual(proc.returncode, engine_gate.EXIT_FAILED, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
