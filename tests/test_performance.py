"""Regression guards from the performance baseline (P03-T006/T007).

Finding (2026-09-24): after `strip_comments`, a comment block becomes lines
of spaces. MULTILINE patterns starting with `^\\s*` then (a) backtracked over
the whole whitespace block from every line start — quadratic, 98 s for one
rule on a 69 MB corpus — and (b) could start their match on an earlier blank
line, so the reported line pointed at the top of the comment block instead of
the declaration. `^[ \\t]*` expresses the intent (indentation only).
"""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from _support import cli_json, make_tree

from ruttla.checks.apple import _release_common
from ruttla.checks.python.regex_redos import judged_calls
from ruttla.checks.universal import brand
from ruttla.checks.universal._catalog_references import _literal_references
from ruttla.checks.web import netlify_deploy
from ruttla.cli import main
from ruttla.config import Config
from ruttla.context import Context
from ruttla.discovery import strip_comments
from ruttla.engine import load_checks, run_checks
from ruttla.models import Status

REPO = Path(__file__).resolve().parents[1]
# 668 literal patterns were judged on 2026-12-25; far fewer means the walk broke.
MIN_JUDGED_PATTERNS = 500


class CommentBlockTests(unittest.TestCase):
    def test_line_number_points_at_declaration_not_comment_block(self) -> None:
        swift = "import SwiftUI\n" + "// note\n" * 30 + "\nclass VM: ObservableObject {}\n"
        with make_tree({"App/VM.swift": swift}) as tmp:
            _, report = cli_json(tmp, "--check", "apple.mainactor_missing_on_observable")
        finding = report["results"][0]["findings"][0]
        self.assertEqual(finding["line"], 33)


class StripCacheTests(unittest.TestCase):
    """Many checks read the same file; its comments are stripped once per run."""

    def test_one_file_is_stripped_once_and_the_cache_ends_with_the_run(self) -> None:
        strip_comments.cache_clear()
        first = strip_comments("a(); // note", ".ts")
        self.assertIs(strip_comments("a(); // note", ".ts"), first)
        with make_tree({"src/app.ts": "const a = 1; // note\n"}) as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                main([str(tmp), "--json"])
        self.assertEqual(strip_comments.cache_info().currsize, 0)


class BacktrackingShapeTests(unittest.TestCase):
    """The budget guard reads patterns instead of timing them: no clock, no load."""

    def test_no_shipped_pattern_has_a_backtracking_shape(self) -> None:
        # Direct call, not a scan: the scan skips files that define rules and probes,
        # which is where nearly every pattern of this repository lives.
        judged, bad = 0, []
        for path in sorted((REPO / "src" / "ruttla").rglob("*.py")):
            for call, line_start, repeat in judged_calls(path.read_text(encoding="utf-8")):
                judged += 1
                if line_start or repeat:
                    bad.append(f"{path.relative_to(REPO).as_posix()}:{call.lineno}")
        self.assertGreater(judged, MIN_JUDGED_PATTERNS)
        self.assertEqual(bad, [])


class LargeTreeTests(unittest.TestCase):
    def test_netlify_only_reads_shell_make_and_package_candidates(self) -> None:
        with make_tree({"script": "#!/bin/sh\nnetlify deploy --prod\n",
                        "deploy.sh": "netlify deploy --site example\n",
                        "asset.png": b"arbitrary bytes"}) as tmp:
            with patch.object(netlify_deploy, "is_rule_definition_file",
                              wraps=netlify_deploy.is_rule_definition_file) as check_source:
                result = netlify_deploy.check_netlify_deploy(Context(root=tmp, config=Config()))
        self.assertEqual({call.args[0].rel for call in check_source.call_args_list},
                         {"script", "deploy.sh"})
        self.assertEqual(result.status, Status.FAIL)
        self.assertEqual(result.units_examined, 2)
        self.assertEqual([finding.file for finding in result.findings], ["script"])

    def test_brand_regexes_run_only_for_possible_matches(self) -> None:
        searched = []
        compile_brand = brand.brand_pattern

        def instrument(ctx, name):
            pattern = compile_brand(ctx, name)

            class Pattern:
                def finditer(self, body):
                    searched.append(name)
                    return pattern.finditer(body)

            return Pattern()

        names = ["KIS", *(f"Missing{i}" for i in range(24))]
        with make_tree({"App.tsx": "export const A = () => <h1>Hallo Kİſ</h1>;\n"}) as tmp:
            with patch.object(brand, "brand_pattern", side_effect=instrument):
                result = brand.check_brand_hardcoded(Context(root=tmp, config=Config(brand_names=names)))
        self.assertEqual(searched, ["KIS"])
        self.assertEqual(result.status, Status.FAIL)
        self.assertIn("Kİſ", result.findings[0].message)

    def test_large_catalogue_checks_overlapping_literal_references_in_one_pass(self) -> None:
        class CountedText(str):
            passes = 0

            def __iter__(self):
                self.passes += 1
                return super().__iter__()

            def __contains__(self, value):
                raise AssertionError("A large catalogue must not rescan the text for each key")

        used = {"menu.start", "start", "art", "Öffnen", "baba", "aba", "bab", "word\nsuffix"}
        missing = {"unused" + str(i) for i in range(24)}
        text = CountedText("t('menu.start') t('Öffnen') bababa word\nsuffix")
        self.assertEqual(_literal_references(text, used | missing), used)
        self.assertEqual(text.passes, 1)

    def test_apple_release_checks_reuse_inventory_and_parse_per_scan(self) -> None:
        project = "App.xcodeproj/project.pbxproj"
        checks = ["apple.release.app_sandbox_missing", "apple.release.signing_team_missing",
                  "apple.release.plist_syntax", "apple.release.xcstrings_json"]
        fixture = _release_common._project_fixture(
            SDKROOT="macosx", ENABLE_APP_SANDBOX="NO", DEVELOPMENT_TEAM="ABCDE12345",
            CODE_SIGN_ENTITLEMENTS="App.entitlements",
        )
        with make_tree({project: fixture, "Info.plist": "<plist><broken>"}) as tmp:
            load_checks()
            with (patch.object(_release_common, "_pbx_objects_by_isa",
                               wraps=_release_common._pbx_objects_by_isa) as parse,
                  patch.object(_release_common, "_collect_files", wraps=_release_common._collect_files) as collect):
                def scan():
                    ctx = Context(root=tmp, config=Config())
                    return {result.check_id: result.status for result in run_checks(
                        ctx, only_platform=None, only_checks=checks, changed=None)}

                statuses = scan()
                self.assertEqual(statuses["apple.release.app_sandbox_missing"], Status.FAIL)
                self.assertEqual(statuses["apple.release.signing_team_missing"], Status.PASS)
                self.assertEqual(statuses["apple.release.plist_syntax"], Status.FAIL)
                self.assertEqual(statuses["apple.release.xcstrings_json"], Status.UNMEASURED)
                self.assertEqual(parse.call_count, 1)
                self.assertEqual(collect.call_count, 1)

                (Path(tmp) / project).write_text(fixture.replace("ENABLE_APP_SANDBOX = NO",
                                                                 "ENABLE_APP_SANDBOX = YES"), encoding="utf-8")
                self.assertEqual(scan()["apple.release.app_sandbox_missing"], Status.PASS)
                self.assertEqual(parse.call_count, 2)
                self.assertEqual(collect.call_count, 2)


if __name__ == "__main__":
    unittest.main()
