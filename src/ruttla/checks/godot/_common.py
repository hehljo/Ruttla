"""Shared Godot source selection; no rules registered here."""

import re

from ruttla.core import Context

PLATFORM = "godot"

# Tests, Messläufe und Werkzeuge sind kein Spiel: Sie laufen einmal und zeigen niemandem Text.
NOT_THE_GAME = re.compile(
    r"(?i)(?:^|/)(?:tests?|benchmarks?|tools?|werkzeuge|prototyp\w*)/|(?:^|/)test_[^/]*$|_test\.gd$")


def _gd(ctx: Context):
    return ctx.files(".gd")
