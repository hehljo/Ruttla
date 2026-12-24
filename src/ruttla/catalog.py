"""Public rule catalog: ``--list --format json``, ``--explain`` and docs/RULES.md.

Guideline strings in the rules name the maintainer's original guideline
documents (e.g. ``CLAUDE.md § Grundsatz C``), which are not public. Each
guideline family is mapped here to a public section of docs/GUIDELINES.md
(P01-T006), so every rule's rationale is reachable without private context.
"""

from __future__ import annotations

import json
import re

from .registry import REGISTRY, Check

GUIDELINES_DOC = "docs/GUIDELINES.md"

# (prefix of the guideline string, anchor in docs/GUIDELINES.md, one-line
# public summary). First match wins, so more specific prefixes come first.
GUIDELINE_FAMILIES: list[tuple[str, str, str]] = [
    ("docs/GUIDELINES.md § Safe-area ownership", "safe-area-ownership",
     "A physical safe-area inset needs one spacing owner; margin plus padding can add it twice."),
    ("docs/GUIDELINES.md § Local Swift package prerequisites", "local-swift-package-prerequisites",
     "Literal local Swift package paths need Package.swift before Xcode resolves dependencies."),
    ("GUIDELINES.md § Animated GLB models", "animated-glb-models",
     "One skinned mesh instead of hundreds of animated mesh nodes keeps draw calls low."),
    ("GUIDELINES.md § Linux host preflight", "linux-host-preflight",
     "Explicit host snapshots separate a reproduced tzdata defect from live VPS capabilities."),
    ("docs/GUIDELINES.md § Browser-Supabase im Remote-Dev-Modus", "browser-supabase-remote-dev",
     "Remote browser hosts must use a Supabase URL reachable from the browser."),
    ("docs/GUIDELINES.md § REST-Attrappe ohne select-Projektion", "rest-mock-select",
     "A PostgREST mock must project rows onto the requested select columns like the real server."),
    ("docs/GUIDELINES.md § Anbieter-Anmeldung in der Capacitor-Hülle", "capacitor-oauth-native-return",
     "OAuth in a Capacitor shell needs a native return URL; otherwise Supabase silently falls back to the Site URL."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 15 (Anzeigename", "capacitor-display-name-build-setting",
     "A Capacitor iOS target needs the display name as a build setting; the template writes it nowhere else."),
    ("~/.claude/guides/ios-store-release.md § Store-Export", "store-export-cloud-signing",
     "Automatic export signing with an API key needs cloud-managed distribution certificates; export manually otherwise."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 9 Web-APIs in WKWebView", "capacitor-plugin-thenable",
     "A Capacitor plugin proxy answers then(); resolving a promise with it hangs forever."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § Store-Pflichten", "required-reason-api",
     "Required-reason APIs in the app binary need a declared reason in a privacy manifest (ITMS-91053)."),
    ("docs/GUIDELINES.md § Mail-Anmeldung ohne eigenen SMTP", "supabase-email-login-smtp",
     "Email login needs its own SMTP; Supabase's default sender is rate-limited and team-only."),
    ("~/.claude/guides/supabase-deploy.md § Server-Felder", "supabase-server-fields",
     "A trigger protecting server-owned fields must also cover INSERT, without an exists-skip window."),
    ("~/.claude/guides/supabase-deploy.md § Edge Function als Webhook", "supabase-webhook-verify-jwt",
     "verify_jwt = false is only safe when the function verifies the caller's signature itself."),
    ("GUIDELINES.md § Server-only boundary", "server-only-boundary",
     "Private server modules must not enter browser runtime import graphs."),
    ("Apple:", "apple-platform-documentation",
     "Apple developer documentation for the named key, entitlement or file format."),
    ("Apple Asset Catalog", "apple-platform-documentation",
     "Apple developer documentation for the named key, entitlement or file format."),
    ("CLAUDE.md § Fremde APIs", "keep-the-rejection-reason",
     "A failing external call keeps the provider's full reason; output is shortened from the end."),
    ("CLAUDE.md § Zugangsdaten gehören nie in eine URL", "credentials-never-in-a-url",
     "Passwords and one-time codes travel in a request body or header, never in a URL."),
    ("CLAUDE.md § Architektur-Grundsatz A", "principle-a-single-source-of-truth",
     "Derived values are computed from one source, never copied by hand."),
    ("CLAUDE.md § Grundsatz A", "principle-a-single-source-of-truth",
     "Derived values are computed from one source, never copied by hand."),
    ("CLAUDE.md § Grundsatz B", "principle-b-lab-flags-are-compile-time-constants",
     "Experimental code is switched by statically evaluable flags."),
    ("CLAUDE.md § Grundsatz C", "principle-c-visible-text-lives-in-a-catalog",
     "Visible text lives in a catalog; no concatenation, no orphan keys."),
    ("CLAUDE.md § Lokalisierung", "principle-c-visible-text-lives-in-a-catalog",
     "Visible text lives in a catalog; localization is resolved by the UI environment."),
    ("CLAUDE.md § Grundsatz D", "principle-d-hardware-behind-an-interface",
     "Hardware access is isolated so logic is testable without the device."),
    ("CLAUDE.md § Grundsatz E", "principle-e-protocols-evolve-safely",
     "Published formats tolerate unknown values; names follow runtime meaning."),
    ("CLAUDE.md § Gates", "gates-must-not-lie",
     "A gate reports the real status: no swallowed exit codes, zero tests is red."),
    ("CLAUDE.md § 'Ein Gate, das aus einem Artefakt liest", "gates-must-not-lie",
     "A gate reports the real status: no swallowed exit codes, zero tests is red."),
    ("CLAUDE.md § 'Ein Anzeigetext ist nie ein Anker'", "anchor-on-identifiers-not-display-text",
     "Logic anchors on identifiers, never on user-visible wording."),
    ("CLAUDE.md § 'Die zweite Liste ist fast nie die letzte'", "one-list-not-two",
     "A value list maintained in two places drifts; derive the second one."),
    ("CLAUDE.md § 'Eine feste Wartezeit misst den Zufall'", "wait-for-state-not-time",
     "Waiting a fixed time measures chance; wait for the state instead."),
    ("CLAUDE.md § 'Frequenz mal Kardinalität'", "frequency-times-cardinality",
     "Per-frame work multiplies by entity count; hot paths stay allocation-free."),
    ("CLAUDE.md § Frequenz mal Kardinalität", "frequency-times-cardinality",
     "Per-frame work multiplies by entity count; hot paths stay allocation-free."),
    ("CLAUDE.md § Zustand, Zeit und Nebenläufigkeit", "wait-for-state-not-time",
     "Waiting a fixed time measures chance; wait for the state instead."),
    ("CLAUDE.md § Kommunikationsstil", "no-assistant-traces-in-code",
     "Source code and history carry no AI-assistant signatures."),
    ("CLAUDE.md § Supabase", "secrets-never-in-source",
     "Credentials are recognised by their form and never live in source."),
    ("CLAUDE.md § Existenz ist nicht Wirkung", "existence-is-not-effect",
     "A user-edited setting that is saved and shown but read nowhere else has no effect."),
    ("CLAUDE.md § Konsistenz", "one-list-not-two",
     "A value list maintained in two places drifts; derive the second one."),
    ("CLAUDE.md § Anker", "anchor-on-identifiers-not-display-text",
     "Logic anchors on identifiers, never on user-visible wording."),
    ("CLAUDE.md § Rechtliche Blocker", "web-guidelines",
     "Web: layout, mobile, accessibility, secrets, error and legal requirements."),
    ("CODE_QUALITY_GUIDELINES_WEB.md", "web-guidelines",
     "Web: layout, mobile, accessibility, secrets, error and legal requirements."),
    ("CODE_QUALITY_GUIDELINES_GAMEDEV.md", "game-development-guidelines-godot",
     "Godot: lifecycle order, physics timing, signals, data-driven balance, multiplayer trust."),
    ("CODE_QUALITY_GUIDELINES_RASPBERRY.md", "raspberry-pi-field-device-guidelines",
     "Field devices: isolation, timeouts, validated config, immutable raw data, restarts."),
    ("CODE_QUALITY_GUIDELINES_WPF.md", "wpf-desktop-guidelines",
     "WPF: XAML pitfalls that only fail on the Windows build or at view load, UI scaling."),
    ("CODE_QUALITY_GUIDELINES_DOTNET_UI.md", "wpf-desktop-guidelines",
     "WPF: XAML pitfalls that only fail on the Windows build or at view load, UI scaling."),
    ("CODE_QUALITY_GUIDELINES_UNREAL.md", "unreal-engine-guidelines",
     "Unreal: asset loading, callers, config readers, collision notify, authority."),
    ("IOS_DEBUGGING_GUIDELINES.md", "apple-build-and-debugging-guidelines",
     "Apple builds: identifiers, toolchain, logging, compiler and SwiftUI traps."),
    ("guides/", "apple-build-and-debugging-guidelines",
     "Apple builds: identifiers, toolchain, logging, compiler and SwiftUI traps."),
    ("swiftui_multiplatform_guideline.md", "apple-build-and-debugging-guidelines",
     "Apple builds: identifiers, toolchain, logging, compiler and SwiftUI traps."),
    ("App Review Guidelines", "app-store-review-metadata",
     "App Store metadata: Apple trademarks in name/subtitle/keywords, demo access for App Review."),
    ("GUIDELINES.md § Media pipelines", "media-pipelines",
     "Offline audio/video pipelines: limiter, TTS duration, mux verification, argument quoting."),
    ("GUIDELINES.md § Python services", "long-running-python-services",
     "Long-running Python services: scheduler misfires, token logging, data gaps, retries."),
    ("GUIDELINES.md § Python authentication", "python-authentication",
     "Password comparisons must handle non-ASCII Unicode without runtime errors."),
    ("GUIDELINES.md § Python finalized archives", "python-finalized-archives",
     "Validate finalized ZIP artifacts after closing their writer, with healthy and corrupted controls."),
    ("GUIDELINES.md § Python regex", "python-regex",
     "Regex on untrusted files must stay linear: no ^\\s* under MULTILINE."),
    ("GUIDELINES.md § Internal notes", "internal-notes-stay-local",
     "Session handovers and private roadmaps stay out of published repositories."),
    ("GUIDELINES.md § CI and script runtimes", "ci-and-script-runtimes",
     "Green CI runs with forced-runtime warnings; PowerShell 7 APIs need a version guard."),
    ("GUIDELINES.md § Documentation", "documentation-that-can-be-executed",
     "Docs snippets must be copy-paste safe and diff-clean."),
    ("~/.claude/guides/supabase-deploy.md § Lokaler Stack: CORS ist hinter dem CLI-Gateway nicht messbar",
     "unmeasured-needs-a-cause",
     "A runner that reports \"not measured\" binds the error and names a safe cause."),
    ("~/.claude/guides/supabase-deploy.md § Handgepflegte Kette auf die CLI umstellen",
     "supabase-migrations-cli-chain",
     "Supabase migrations use CLI version names and leave transaction control to the CLI."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md · Untere Tab-Leiste und Safe Area", "bottom-bar-safe-area",
     "Fixed bottom bars reduce the safe-area inset instead of padding it in full."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 14 · resize native", "capacitor-keyboard-resize",
     "Capacitor keyboard resize native shrinks the WebView unreliably; reserve space instead."),
    ("QUALITY_UI_GUIDELINES.md · Keine Emojis in Oberflächen", "no-emoji-in-display-text",
     "Display text avoids emoji-capable characters; iOS renders them as colour emoji."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 14 · Eingabefelder mindestens 16px", "ios-input-font-16px",
     "Input fields use at least 16px text so iOS does not zoom on focus."),
    ("CODE_QUALITY_GUIDELINES_WEB_TO_NATIVE.md § 2", "push-permission-after-interaction",
     "Push permission is requested after a user interaction, not on mount."),
    ("CODE_QUALITY_GUIDELINES_RUST.md § WASM-Bindung", "wasm-view-after-pointer",
     "Typed-array views into WASM memory are built after every call that can grow the memory."),
]


def guideline_family(guideline: str) -> tuple[str, str] | None:
    """(anchor, public summary) for a guideline string, or None."""
    for prefix, anchor, summary in GUIDELINE_FAMILIES:
        if guideline.startswith(prefix):
            return anchor, summary
    return None


def rule_record(check: Check) -> dict:
    record = check.metadata()
    family = guideline_family(check.guideline)
    record["guideline_public"] = (
        {"doc": f"{GUIDELINES_DOC}#{family[0]}", "summary": family[1]} if family else None
    )
    return record


def catalog() -> list[dict]:
    return [rule_record(check) for check in sorted(REGISTRY.values(), key=lambda c: c.id)]


def catalog_json() -> str:
    from . import __version__
    return json.dumps({"tool_name": "ruttla", "tool_version": __version__,
                       "rules": catalog()}, ensure_ascii=False, indent=2)


def _probe_block(files: dict[str, str], limit: int = 40) -> list[str]:
    out = []
    for rel, content in files.items():
        lines = content.splitlines()
        shown = lines[:limit]
        # A fence longer than any backtick run inside the probe (Markdown
        # probes contain their own ``` blocks).
        longest = max((len(run) for run in re.findall(r"`+", content)), default=0)
        fence = "`" * max(3, longest + 1)
        out.append(f"`{rel}`")
        out.append("")
        out.append(f"{fence}text")
        out.extend(shown)
        if len(lines) > limit:
            out.append(f"… ({len(lines) - limit} more lines)")
        out.append(fence)
        out.append("")
    return out


def explain(check_id: str) -> str:
    check = REGISTRY[check_id]
    record = rule_record(check)
    lines = [
        f"{check.id} — {check.title}",
        "",
        f"pack:              {record['pack']}",
        f"default severity:  {record['default_severity']}",
        f"blocking without a profile: {'yes (safe_by_default)' if check.safe_by_default else 'no'}",
        f"lifecycle:         {record['lifecycle']} (introduced in {record['introduced_in']})",
        f"tags:              {', '.join(record['tags'])}",
    ]
    if record["severity_note"]:
        lines.append(f"other severities:  {record['severity_note']}")
    if check.guideline:
        lines.append(f"guideline:         {check.guideline}")
    if record["guideline_public"]:
        lines.append(f"public rationale:  {record['guideline_public']['doc']}")
        lines.append(f"                   {record['guideline_public']['summary']}")
    for ref in record["references"]:
        lines.append(f"reference:         {ref}")
    rationale = record["rationale"]
    lines += ["", "Why it exists:", rationale or "(see the guideline section above)", ""]
    for case in check.self_tests:
        lines.append(f"Probe [{case.expect.value}] {case.name}")
    return "\n".join(lines).rstrip() + "\n"


def rules_markdown() -> str:
    """docs/RULES.md — generated, never edited by hand (P05-T007)."""
    from . import __version__  # noqa: F401  (kept out of the text: stable output)
    rules = catalog()
    by_pack: dict[str, list[dict]] = {}
    for rule in rules:
        by_pack.setdefault(rule["pack"], []).append(rule)
    out = [
        "<!-- ruttla:rule-docs -->",
        "<!-- GENERATED by `python scripts/gen_rule_docs.py` — do not edit. -->",
        "",
        "# Rule catalog",
        "",
        f"{len(rules)} rules in {len(by_pack)} packs. Every rule ships at least one "
        "broken probe (must FAIL) and one healthy probe (must PASS); both are shown "
        "below as the rule's evidence. Rule messages are currently German.",
        "",
        "| Pack | Rules | Blocking without profile |",
        "|---|---:|---:|",
    ]
    for pack in sorted(by_pack):
        items = by_pack[pack]
        out.append(f"| {pack} | {len(items)} | {sum(r['safe_by_default'] for r in items)} |")
    out.append("")
    for pack in sorted(by_pack):
        out += [f"## Pack `{pack}`", ""]
        for rule in by_pack[pack]:
            check = REGISTRY[rule["id"]]
            out += [f"### `{rule['id']}`", "", f"**{rule['title']}**", ""]
            out.append(f"- Default severity: `{rule['default_severity']}`"
                       + (" — blocking without a profile (`safe_by_default`)"
                          if rule["safe_by_default"] else ""))
            if rule["severity_note"]:
                out.append(f"- Other severities: {rule['severity_note']}")
            out.append(f"- Lifecycle: {rule['lifecycle']}, introduced in {rule['introduced_in']}")
            if rule["guideline"]:
                out.append(f"- Guideline: {rule['guideline']}")
            if rule["guideline_public"]:
                anchor = rule["guideline_public"]["doc"].split("#", 1)[1]
                out.append(f"- Public rationale: [GUIDELINES.md › {anchor}](GUIDELINES.md#{anchor})")
            for ref in rule["references"]:
                out.append(f"- Reference: <{ref}>")
            out.append("")
            if rule["rationale"]:
                out += ["<details><summary>Why it exists</summary>", "", "```text",
                        rule["rationale"], "```", "", "</details>", ""]
            broken = next((c for c in check.self_tests if c.expect.value == "fail"), None)
            healthy = next((c for c in check.self_tests if c.expect.value == "pass"), None)
            for label, case in (("Broken probe (must FAIL)", broken),
                                ("Healthy probe (must PASS)", healthy)):
                if case is None:
                    continue
                out += [f"<details><summary>{label}: {case.name}</summary>", ""]
                out += _probe_block(case.files)
                out += ["</details>", ""]
    return "\n".join(out).rstrip() + "\n"
