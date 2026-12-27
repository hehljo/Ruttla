# Public guideline rationale

Ruttla's rules were distilled from the maintainer's private engineering
guidelines (e.g. `CLAUDE.md § Grundsatz C`, `CODE_QUALITY_GUIDELINES_WEB.md § 5b`).
Those documents are not public. Each rule still carries its original
`guideline` string for traceability, and this page explains every guideline
family in public terms. `ruttla --explain <check_id>` and
[`RULES.md`](RULES.md) link each rule to its section here.

This page deliberately does **not** list rule IDs per section — that would be
a second, hand-maintained list. The mapping lives in code
(`ruttla.catalog.GUIDELINE_FAMILIES`) and is rendered into `RULES.md`.

---

## Cross-cutting principles

### Isolated database test evidence

A test runner must refuse an existing container, use a fresh owned name and bind
test database ports to loopback. Stop only its own container; preserve data and
primary failure status. A successful suite total cannot hide an empty section:
require each declared case exactly once and check both database-client and report
parser exits. FATAL/PANIC and setup failures remain failures even beside positive
verdicts. Historical migration exceptions need the measured SQL exit and exact
error signature; connection failures and different errors in that file stay red.
Healthy reports/runner I/O precede independent defective probes. PostgreSQL with
stub auth/Storage functions proves local SQL/RLS, not HTTP auth, Storage, Realtime
or hosted permissions. These are runner guidance, not a speculative source rule.

### Authenticated integration and resource evidence

Distinguish stub-based SQL/RLS, real local Auth/REST/Storage/Realtime, authenticated
browser actions, native repository replay and physical devices. Complete services
are not complete business acceptance. Precisely tolerated historical migration
errors remain coldstart defects. Verify UI writes independently through persisted
rows, relations, money, status and UTC; test limits by a prohibited direct write too.
Browser network-idle is not rendered authenticated readiness. Wait for concrete
visible navigation and allowed actions before measuring absence or role restrictions.

Realtime proof requires an actual production-client event at an authenticated peer,
not just an open socket or joined channel. A foreign-account negative test needs
its own working positive control. Test refresh, unsubscribe and late callbacks.
Account switches must remove shared list/detail caches and pending reads before
showing the next identity; observe transient foreign content in the same browser
tab. A token refresh of the same identity is a separate case.

Inject the real native queue/engine/repository with isolated persistence and auth;
do not fall back to shared keychain or global HTTP clients. Queue/container
recreation is not an application-process restart, full/delta sync or multidevice
acceptance. SSH loss can leave an owned remote worker running after fixture
ports close. Recover its original hashed diagnostics without changing the verdict.

Freeze source/resource inventories and canonical contracts before expensive runs.
Even whitespace in a globally hashed contract can invalidate multiple receipts.
Never rebind an old receipt manually. The existing runtime-proof contract checks
freshness and named coverage; it does not execute the target or independently
establish the truth of assertions. These guidance items add no new rule or waiver.

CLI status/auth payloads can contain secrets. Keep only necessary fields in
memory, never copy complete payloads into diagnostics. Validate actual loopback
port bindings and owned container identity before bounded cleanup.

Check destination-volume space and RAM/swap before remote builds. Fresh run
directories accumulate sources, build caches, raw result bundles and archives;
simulator shutdown does not remove them. Measure categories and agree bounded
retention. Remove only explicitly authorized owned caches after completed workers
and hash-verified artifact recovery. APFS container sharing prevents attributing
an entire free-space change to one directory without further measurements.
External output paths need an actual mounted-volume build; GUI defaults do not
override an explicit command-line derived-data path. No static heuristic diagnoses
disk exhaustion, sleep, swap pressure or provider/device readiness completely.

For Android, separate compile/lint from JVM, emulator and device proof. `NO-SOURCE`
is not a test. Report warnings beside a zero-error lint result. String generators
need actual compiler controls for literal percent text, escaped percent, argument
positions, repeated positions and types; XML parsing alone is insufficient.

### Technical text and native test scope

Structured machine identifiers (paths, CLI values, storage keys) are not display
copy. The bounded brand-literal check exempts these only outside explicit UI
sinks; the same slug passed to a UI sink remains a finding. Later dynamic display
needs separate runtime/data-flow review. Direct Swift path-component literals
may include interpolation; the same interpolated literal in a UI sink remains
a finding. Brand names differing only by case must
not duplicate one finding. Parseable Python bootstrap assignments/calls ending
with semicolons are code, not user-visible prose; parsing never executes them.
Actual prose concatenation remains a finding.

A test-only scheme without LaunchAction or ArchiveAction does not need an archive
action when its actual references resolve to XCTest bundles and its entries
explicitly enable testing while disabling archiving. Unknown targets, app
products or archive-enabled entries cannot use that exemption. A real test-only
project may omit DEVELOPMENT_TEAM only if every build configuration explicitly
sets CODE_SIGNING_ALLOWED=NO. Other project metadata checks remain active.
Simulator/XCTest success does not prove app UI, backend access, device behavior
or release signing. These are bounded source checks with healthy/defect controls,
not complete semantic or runtime validation.

### Simulator environment and cleanup evidence

A successful SSH/toolchain/device-list probe does not establish that a simulator
can boot. Record a bounded boot result separately. If the runtime stalls, inspect
host resources, console user and SSH/GUI session context before another test
attempt. Resource pressure and differing sessions are observations, not proven
causes. Restarting a shared simulator service with user IDE sessions open needs
explicit authorization; never turn this into a device erase/reset loop.

Cleanup must have its own bounded process path, logs and failure status without
overwriting the primary test error. Local healthy/error/timeout probes validate
runner behavior; they cannot prove control over stuck operating-system calls on
the remote host. Preserve and hash interrupted diagnostics. A missing current
native receipt remains a runtime-evidence blocker. No deterministic source check
can diagnose this observed host failure, so these are guidance and unmeasured
platform boundaries, not a new rule or an exemption for failed native tests.

Observed `simctl bootstatus` exited zero for terminal `Data Migration Failed`.
Validate the successful terminal state and completion text for the measured
toolchain, reject unknown formats, and declare both device boot checks as named
runtime-proof cases alongside XCTest assertions. Healthy output precedes each
isolated failed-terminal, nonterminal, incomplete-output and nonzero-exit probe.
A separately created owned simulator completed migration; preserve the old
device and diagnostics rather than inferring a root cause or erasing its data.

Run the final source scan after suites finish updating their receipts. A parallel
scan observed a receipt disappearing between discovery and read; this invalidates
the scan snapshot, not the app. Keep that diagnostic and repeat against stable
inputs. App UI proof additionally needs actual test targets, complete resource
inventory and device-bound screenshot attachments; do not treat a successful
component-only target or a simulator environment image as this evidence.

<a id="principle-a-single-source-of-truth"></a>
### Principle A — single source of truth

A value that is derived from another (a brand name in UI text, an asset file
named after the brand, a constant "that must be changed together with X")
is computed from one source, never copied by hand. A comment that says
*"keep in sync with …"* is the warning that the coupling is missing.

<a id="principle-b-lab-flags-are-compile-time-constants"></a>
### Principle B — lab flags are compile-time constants

Experimental ("lab") code is switched by a statically evaluable constant so
bundlers and compilers can remove it from release builds. A flag read through
a function call survives into the shipped artefact.

<a id="principle-c-visible-text-lives-in-a-catalog"></a>
### Principle C — visible text lives in a catalog

Every user-visible string lives in a text catalog, even in a single-language
product. Strings are never concatenated (word order differs between
languages; use placeholders). A half-maintained catalog is worse than none:
orphan keys and untranslated entries look like a source of truth and are not.

The concatenation check reads complete quoted literals before testing the
following operator. Long data URLs must finish within the regression budget;
a real text concatenation after such a literal must still be detected. This
is a bounded syntax check, not proof that every runtime string is localized.

<a id="principle-d-hardware-behind-an-interface"></a>
### Principle D — hardware behind an interface

Hardware access (GPIO, I²C, serial, cameras) is isolated in its own module so
the logic can be tested without the device. The test: can the property be
checked without the real environment?

<a id="principle-e-protocols-evolve-safely"></a>
### Principle E — published formats evolve safely

An enum in a serialised or published format needs an "unknown" fallback, so
an old client can ignore a new value instead of crashing. Shared runtime
terms are named after what they mean at runtime, not after the UI that first
showed them — a second client does not have that UI.

<a id="gates-must-not-lie"></a>
### Gates must not lie

Aggregate runners must launch the actual declared receipt writers, with gate
sabotage in separate steps. Source reachability is advisory, not runtime proof;
see [aggregate proof writers](PROOF_RUNNER.md) for supported syntax and limits.

A quality gate reports the real status or none at all:

- the exit status of a pipeline is that of its **last** command —
  `gate | tail` always reports `tail`'s success;
- "zero tests found" is red, not green;
- a gate that reads from a git-ignored artefact checks whatever happened to
  be built last, not the current source.

Distinguish pipelines in a command's arguments from pipelines filtering the
command itself. In `out=$(gate $(list | grep pattern)); status=$?`, the status
belongs to `gate`. In `out=$(gate | head); status=$?`, it belongs to `head`.
The offline check covers these direct substitutions, including wrapped
lines; it does not prove full shell control flow, dynamic commands, or heredocs.

Integration evidence also has separate levels: a configured MCP server is
not necessarily a tool available in the current session. A successful
initialization is not proof of access to the intended account or resource.
Verify actual session tools and a scoped read operation; direct official API
access can provide the latter independently. Offline scans cannot measure
authentication, permissions, resource ownership, or email delivery.

<a id="interaction-before-final-artwork"></a>
### App workflow — core interaction before final asset polish

Start with the product benefit, its primary action and the central navigation
path. Use a short interactive prototype only to resolve a concrete interaction
question. Once that question is answered, continue in small vertical slices in
the actual app, using real data and error states and respecting its safety and
identity contracts. Avoid a prolonged standalone artwork or mockup phase.

Consider design from the beginning: use shared theme tokens, localization and
accessibility and establish a coherent visual direction. Refine final artwork,
logo, typography and animation against working app screens. Early assets can
still be justified when they are needed to test a specific interaction.

A prototype with sample data demonstrates only the interaction it exercises.
It does not prove integration, native focus or input behavior, device
performance or safety. Record app tests separately from prototype tests and
identify which target-platform checks remain unmeasured. For a TV interface,
include remote navigation, focus and return, reading distance and reduced
motion. Decorative motion must not delay input or add an artificial launch
wait; preserve timing that belongs to a verified domain or playback contract.

This is a workflow guideline, not a static source-code rule. An offline scan
cannot reliably establish project chronology, visual quality or device
usability; absence of a finding must not become an automatic PASS. Use a
repeatable platform checklist with the tested revision, scenario, expected
result and observed result instead.

References: <https://developer.apple.com/tutorials/develop-in-swift/build-an-interactive-prototype>,
<https://developer.apple.com/design/human-interface-guidelines/designing-for-tvos/>,
<https://developer.apple.com/design/human-interface-guidelines/launching/>,
<https://developer.apple.com/design/human-interface-guidelines/motion/>.

<a id="sample-payload-contract-scope"></a>
### Sample payloads prove only their contract branch

Inspect the actual files and parsed product/type nodes in a test archive.
An XML sample for one product can demonstrate the shared order structure
without demonstrating a different product's payload. Record which fields and
branches are evidenced; preserve the useful common structure instead of
calling the entire example missing. A valid document is not proof that the
provider accepts the target product, its file references or its production
trigger. Reconcile the target product specification with the interface
description and obtain explicit confirmation where they differ. Keep local
format validation, a provider's non-production import test and an authorised
production order as separate results. This is integration guidance; there is
no generic offline PASS for an unknown provider contract.

<a id="anchor-on-identifiers-not-display-text"></a>
### Anchor on identifiers, not display text

Logic that finds its position through visible wording (`indexOf("Save")`)
breaks with the next copy edit or translation. Anchor on IDs, keys or
structure.

<a id="one-list-not-two"></a>
### One list, not two

The same list of values maintained in two places drifts. The second list is
almost never the last one; derive it from the first.

<a id="existence-is-not-effect"></a>
### Existence is not effect

A setting the user edits, that is loaded into the editor, shown and saved back,
only touches its own editor. It has an effect once a consumer outside the editor
reads it and computes with it. Saved and displayed is not the same as used.

<a id="wait-for-state-not-time"></a>
### Wait for state, not time

A fixed sleep measures chance. Wait for the state you need (signal, frame,
event) — otherwise the result depends on machine speed.

<a id="frequency-times-cardinality"></a>
### Frequency × cardinality

Work on a hot path is never "one line": it runs per frame × per entity.
Allocation, I/O and logging in `_process`-style callbacks multiply.

<a id="no-assistant-traces-in-code"></a>
### No assistant traces in code

Source code and commit history carry no AI-assistant signatures or
conversational leftovers. Using an assistant is fine; leaving its trace in
the product is not.

<a id="secrets-never-in-source"></a>
### Secrets never in source

Credentials are recognised by their **form** (prefixes, structure, entropy),
not by variable names, and never live in source or in client bundles.
Placeholders and examples are not secrets.

<a id="credentials-never-in-a-url"></a>
### Credentials never in a URL

Passwords and one-time codes travel in a request body (form-urlencoded or
JSON) or a header — never in a URL. A URL is logged verbatim by the HTTP
stack on every connection error (on Apple platforms in
`NSErrorFailingURLStringKey`), by proxies and by server access logs.
Observed 2026-10-06: a Synology client sent `passwd=` as a GET query item; a
copied Xcode console log carried the password in plain text, several times
per failed attempt. The rule examines the assignment to the URL, not the
parameter array: the same array encoded into `httpBody` is the fix.

<a id="documentation-that-can-be-executed"></a>
<a id="keep-the-rejection-reason"></a>
### Keep the rejection reason

Many command-line clients print the plan or the request first and the
provider's verdict last. An error message cut to the first N characters of
stdout/stderr shows the plan and drops the reason, so the next attempt is a
guess. Shorten from the end, or write the full response to a report file
before raising. Verify a fix with the provider's own wording, never with a
second blind attempt.

### Documentation that can be executed

Shell snippets in docs are copied verbatim. An unquoted `<HOST_IP>`
placeholder becomes an I/O redirection in a POSIX shell. Markdown with
trailing whitespace or blank lines at the end fails `git diff --check`.
Documented result values (`Reason (`a` / `b`)` in a table) must be the exact
strings the code emits — a summarised `disconnect` hides the real
`hunter_disconnect`.

<a id="ci-and-script-runtimes"></a>
### CI and script runtimes

A green CI run can still carry runtime warnings: an official action on a
major version that targets an outdated Node.js is forced onto a newer runtime
and only says so in the annotations. The thresholds are measured from each
tag's `action.yml`, not guessed. Scripts that call an API only available in
PowerShell 7 (`ProcessStartInfo.ArgumentList`, `ForEach-Object -Parallel`)
declare `#Requires -Version 7` or check the major version, so Windows
PowerShell 5.1 fails with a clear message instead of a cryptic one.

A gate that searches a log for errors must not depend on a tool the runner
may lack. `rg` is present in many agent shells but not in a plain login
shell; there `if rg -q ERROR log; then fail` exits 127, reads as "no match"
and passes every log. Absence checks use POSIX `grep -E`, or check
`command -v` first and stop as not measured.

<a id="internal-notes-stay-local"></a>
### Internal notes stay local

Session handovers and the private master roadmap describe work in progress,
local paths and open problems. They belong in the working copy, not in what a
push publishes: keep them in `.gitignore`. Once pushed, they remain in the
history even after deletion.

---

## Platform guideline families

<a id="apple-platform-documentation"></a>
### Apple platform documentation

Rules whose guideline starts with `Apple:` cite Apple's developer
documentation for the named Info.plist key, entitlement, scheme or file
format (String Catalogs, asset catalogs, App Sandbox,
`LSApplicationCategoryType`, distribution). Several of these requirements
only surface in App Store Connect after upload — the local build stays green.
SwiftUI focus should land on a visible interactive element; a transparent
1-pixel focus target is an advisory usability finding, not a compile error.
The local scheme test check reads `TestAction` and XCTest target references;
Xcode Cloud workflow actions and destinations are configured separately and
cannot be inferred from the scheme XML.
References: [SwiftUI Focus](https://developer.apple.com/documentation/swiftui/focus),
[Xcode test plans and schemes](https://developer.apple.com/documentation/xcode/organizing-tests-to-improve-feedback),
[Xcode Cloud workflow actions](https://developer.apple.com/documentation/xcode/configuring-your-xcode-cloud-workflow-s-actions).

<a id="app-store-review-metadata"></a>
### App Store review metadata

Rules whose guideline starts with `App Review Guidelines` read the store
texts at their source — fastlane `metadata/<locale>/*.txt` or JSON profiles
whose locale blocks carry a `subtitle`/`reviewNotes` — before anything is
submitted. Apple product names (Mac, iPhone, iCloud, …) in the app name,
subtitle or keywords are rejected under guideline 5.2.5/2.3.7; in the
description a referential use is tolerated, so that is a warning. Review
notes that decline a demo account, or describe a sign-in with credentials
without one, are a warning: App Review only accepts this when the reviewer
can provide the counterpart (e.g. any SMB server), not for proprietary
backends. Whether Apple can reach the backend is not measurable from text.

Guideline 1.2 explicitly covers AI content creation apps, even when nothing is
public. `store.ai_generation_safeguards_missing` warns when a mobile app
project calls an image generation API but contains no moderation call or no
reporting path. It is a warning because one app was approved with reporting
only. It does not measure whether the filter covers every generation path or
works; that needs a run with prohibited input. Developer tooling
(`scripts/`, `tools/`, tests) is excluded.
References: [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/),
[Guidelines for using Apple trademarks](https://www.apple.com/legal/intellectual-property/guidelinesfor3rdparties.html).

<a id="apple-build-and-debugging-guidelines"></a>
### Apple build and debugging guidelines

Practical traps from real Xcode/Swift projects: bundle identifiers that
diverge between Info.plist and build settings, `Bundle.module` without an SPM
resource target, force-unwraps and `print` in production code, APIs used
above the deployment target without `#available`, SwiftUI container and
navigation traps, Swift concurrency (`@MainActor` on observable state, UI
updates off the main actor), SwiftData `#Predicate` captures, and fix hints
that must only name APIs that actually exist.

<a id="web-guidelines"></a>
### Web guidelines

- **Endpoints** come from one registry, not literals scattered in code.
- **Layout:** `1fr` means "at least as wide as the content"; equal columns
  need `minmax(0, 1fr)`. Mobile viewports need `dvh`, not `vh`. Touch targets
  should be at least 44×44 px (WCAG 2.5.5, Apple HIG).
- **Accessibility:** every control needs an accessible name. In Germany the
  Barrierefreiheitsstärkungsgesetz (BFSG) applies to many consumer services
  since 28 June 2025.
- **Secrets:** variables with public prefixes (`VITE_`, `NEXT_PUBLIC_`,
  `REACT_APP_`) end up in the shipped bundle.
- **Errors and state:** a fetch without an error branch swallows 403s; an
  empty JavaScript/TypeScript `catch` discards the exception without reporting
  or recovery; distinguish activity flags from unresolved results; React
  StrictMode double-mounts expose resources without cleanup; undefined CSS
  custom properties fail silently. Empty catches can be intentional for
  best-effort operations, so Ruttla reports them as advisory findings.
- **Boolean scope:** dialog visibility, checkbox values and ongoing work can
  legitimately use `true`/`false`. Names such as `isOpen`, `isSaving` or
  `isChecked` do not establish a three-state business contract. The bounded
  `web.loading_without_null_state` advisory only inspects explicit
  `useState<boolean | null>` / `useState<null | boolean>` contracts with literal
  initializers. A boolean initializer is a review hint, not proof of a defect:
  a result may already be known or cached. Other types, aliases and indirect
  initializers remain unmeasured. No automatic nullable rewrite for UI flags.
  References: [React useState](https://react.dev/reference/react/useState),
  [TypeScript null and undefined](https://www.typescriptlang.org/docs/handbook/2/everyday-types.html#null-and-undefined).
- **Authentication evidence:** a PIN component or an unlock response does not
  establish that startup uses it or that the server enforces access. Exercise
  wrong/correct PIN, reload, expiry, profile switching, and direct read/write/
  backup calls without a session or with another profile's session. Resolve
  transaction ownership server-side; do not trust caller-selected profile IDs.
  A local browser lock and a server authentication session are separate claims.
- **Async edits and failures:** keep an editor open until persistence succeeds;
  retain input on failure and prevent duplicate submission. Independently inject
  initial-load and background-refresh failures: stop the initial loading state
  with an actionable retry; retain the same profile's cached data on a transient
  refresh failure, but clear it on profile change or loss of authorization.
  Slow synchronization must not create overlapping requests indefinitely.
  These are browser/API behavior contracts, not universal source regexes.
- **Reusable runtime gates:** bind named cases for those behaviors to actual
  source, configuration and runner hashes using `quality.contract_runtime_evidence`.
  Record inputs before testing, count completed cases, invalidate previous proof
  before retrying, and publish success only after all required cases finish.
  Verify healthy evidence first, then missing case, zero checks, failed case and
  stale-source defects separately. Ruttla checks declared freshness/completeness
  offline; it neither executes the target nor authenticates self-reported tests.
- **Legal:** German sites need an imprint (§ 5 DDG) and a privacy policy
  (GDPR Art. 13) before deployment.
- **Draft recovery:** React state does not survive reloads or discarded tabs.
  Agree the scope before storing sensitive drafts; save edits, restore before
  editing, show storage failures, and provide explicit deletion and a backup.
  Test unsent input, background/freeze, reload, browser restart and concurrent
  tabs in a real browser. Do not rely on `unload` to save mobile data. The
  bounded `web.textarea_draft_memory_only` advisory covers direct React state
  and visible Web Storage paths; indirect hooks/IndexedDB need browser proof.
  References: [Page Lifecycle](https://developer.chrome.com/docs/web-platform/page-lifecycle-api),
  [IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API).

<a id="game-development-guidelines-godot"></a>
### Game development guidelines (Godot)

Values that `_ready()` reads are set **before** `add_child()`; physics queries
before the physics server's first step measure nothing; per-frame warnings are
noise that hides real bugs; balance values live in data, not constants;
nodes communicate via signals or exported references instead of fragile
`get_node("../..")` paths; `any_peer` RPCs must verify the sender; the main
scene configured in `project.godot` must exist; the project root stays tidy;
declarations are typed; visible UI text goes through `tr()`.

Decorative HUD controls whose default mouse filter is STOP (`Panel`,
`PanelContainer`, `ColorRect`, `RichTextLabel`, `ProgressBar`, plain
`Control`) swallow clicks before `_unhandled_input` sees them; measured with
`Viewport.push_input`, PASS and IGNORE let the click through. Leaving a
session sets an `OfflineMultiplayerPeer`, not `null` — with `null`,
`is_server()` is false and the next local session has no authority.

Explicitly connected Area physics callbacks must defer collider changes using
`set_deferred()` or a deferred geometry helper. The bounded
`godot.collider_write_in_physics_signal` advisory checks typed onready collider
references and direct same-file calls. Scene connections, dynamic flags,
closures, awaits and cross-script reward chains require a real engine project
proof; absence of this source pattern proves no runtime safety.
See [Godot's CollisionShape2D contract](https://github.com/godotengine/godot/blob/master/doc/classes/CollisionShape2D.xml).

`godot.scroll_without_drag_probe` warns when a Godot project contains a
ScrollContainer list with buttons/cards but no source call to `drag_scrolls()`
or `reach_by_drag()`. Buttons or PanelContainers can retain the touch drag;
programmatic `ensure_control_visible()` does not exercise that input path.
The warning is advisory by default, not a diagnosis of a broken mouse filter.

The source-only check groups files by their nearest `project.godot`. It counts
each candidate ScrollContainer declaration in scenes or `.new()` in GDScript,
not the number of findings. Static button/card descendants qualify a scene;
project-wide dynamic button/card construction also qualifies scenes and script
containers. Native button classes and named GDScript subclasses (including
transitive `class_name`/`extends` chains) are supported. A scene containing only
labels, with no dynamic button/card construction, is unmeasured. Missing Godot
projects or absent candidates are unmeasured even if a probe call exists.

Healthy example: a scene with a Button beneath its ScrollContainer plus a
test script calling `await RuttlaScrollProbe.drag_scrolls(scroll, origin)`.
Removing that call, or replacing it with `ensure_control_visible()`, produces
a finding at the ScrollContainer declaration. Comments, strings, method
definitions and internal calls in `class_name RuttlaScrollProbe` do not count.
Installing the addon alone cannot make the check pass. Normal inventory
exclusions apply, including `addons`; the check does not inspect excluded
addon versions or execute target code.

False-positive/coverage limits: dynamic construction is project-wide, without
proving that the created button is attached to each scroll list. Desktop-only
lists and custom gesture tests using other method names can receive this
advisory; review them explicitly. Preload aliases, anonymous/path-based custom
inheritance and instanced/inherited scene contents are not resolved. A named
call can be unreachable, unrelated, stale or fail at runtime; PASS establishes
only source presence somewhere in the same project, never coverage of every
list, fresh execution, working gestures or device acceptance. Runtime tests
must swipe from a visible button/card, measure scroll movement and target
reachability, and assert that no purchase/join action occurred during the drag.
References: [ScrollContainer](https://docs.godotengine.org/en/stable/classes/class_scrollcontainer.html)
and [Control mouse filters](https://docs.godotengine.org/en/stable/classes/class_control.html#enum-control-mousefilter).

Simulation proofs must bind the complete case matrix, clean engine log and
report to current source hashes; generated balance resources must also appear
in the exported PCK. Healthy runs precede individually broken callback,
statistics and export probes. Bot win rates do not measure human enjoyment or
native device performance.

Source-bound proof membership must be derived for growing source directories,
not duplicated as a hand-maintained file inventory. Use version-1 contract
`source_globs` plus deliberate exclusions; retain exact `sources` only for
mandatory individual inputs. Generated ignored results need explicit
`include_ignored_globs`. Re-resolve membership before and after testing: a new
file must invalidate a receipt, a deleted derived file changes its set, and a
missing exact path is invalid input with an actionable error, never success.
Healthy legacy/derived receipts and isolated addition/deletion controls live
in `tests/test_project_contracts.py`; the existing
`quality.contract_runtime_evidence` check enforces freshness without launching
target code. See [the input contract](CONTRACTS.md#project-runtime-proof-inputs-ruttla-contractsjson-version-1).

For render-tick writes to Godot MultiMeshes, retain global physics interpolation
and check the effective setting of each affected mesh in the live scene. Record
positive motion of visible instances and reject the engine's out-of-physics
interpolation warning in the rendered run. A static setter match cannot establish
the call phase, resource owner or effective inherited node mode. Use the runtime
proof contract to bind the rendered cases to current code and assets.

<a id="raspberry-pi-field-device-guidelines"></a>
### Raspberry Pi / field device guidelines

The field is hostile: hardware and network I/O needs timeouts; bare
`except:` turns a hardware failure into silence; configuration is validated
before the service starts; raw measurements are append-only (corrections are
stored as offsets next to them); long-running services declare a restart
policy; hardware access is isolated (Principle D).

For GPIO services using `lgpio`, its notification files use a relative path:
the service's working directory must remain writable by its user after all
systemd mount restrictions are applied. Declare the pin factory explicitly
so an unavailable driver does not silently fall back to an incompatible
implementation. Avoid redundant overlapping writable binds beneath a hidden
home directory; check the final mount namespace on the target device.
On Pi 5, gpiozero may select gpiochip4 or gpiochip0 depending on the kernel;
the device policy must allow the actually selected chip. See the
[gpiozero implementation](https://gpiozero.readthedocs.io/en/stable/_modules/gpiozero/pins/lgpio.html).

These are target-device checks, not automatic passes. The current declarative
format cannot compare captured working-directory and read-only path values
or prove device-node availability; a source scan leaves those runtime claims
unmeasured. Confirm service restart, input-edge logging and actual image/upload
delivery separately; a dashboard test does not exercise the physical contact.

<a id="wpf-desktop-guidelines"></a>
### WPF desktop guidelines

Many WPF mistakes only surface on the Windows build or when a view loads,
which is expensive when Linux is the development host and CI is the only
Windows build: `new Thickness(a, b)` does not compile (1 or 4 arguments);
`Style` must not be set as attribute and property element at once;
`Run.Text` binds TwoWay by default and crashes on read-only sources unless a
`Mode` is given; a literal `CommandParameter` always arrives as `string`, so
`RelayCommand<int>` throws; a custom ComboBox template needs
`PART_EditableTextBox` for editable ComboBoxes; UI scaling belongs in font
resources, not in a bound `LayoutTransform`; `async void` is for event
handlers only.

Height-limited content-sized dialogs need an actual vertical scroll path for
long descriptions, screenshots and forms. Auto Grid rows plus
`SizeToContent="Height"` do not create scrolling. Prefer a bounded scrollable
content row and a separate action footer; do not blindly enable horizontal
Auto measurement. The XML rule is advisory and measures only explicit whole-
content scrolling, scrollable star rows and simple non-scrollable auto forms.
Resource/template-only scrollbars and collapsed branches do not count.
Custom controls, dynamic sizes and local list scrollbars remain unmeasured;
structural PASS does not prove rendered button reachability. Test low height,
large text, mouse and keyboard on Windows.

For external edits to a persistent board, flush UI changes before reading a
snapshot, compare that snapshot immediately before the write, protect semantic
slots and use one transaction for the complete batch. Reload after the external
write without flushing a stale UI model. Closing/cancelling a staged adjustment
must discard that adjustment; explicit skip is a different action. Preserve
import identities, export locks and existing conflicts. Compare complete old/new
profile rules, and check absences on every calendar day touched by overnight
duties. These behaviours require project-bound database regression tests;
a keyword check does not establish transaction or cancellation correctness.
Source-bound receipts can guard freshness and required case coverage, but do
not execute or authenticate target tests and do not certify native UI.

<a id="unreal-engine-guidelines"></a>
### Unreal Engine guidelines

`FObjectFinder` fails silently unless there is an else branch; modular skeletal
meshes need a leader pose component or they stay in T-pose; a gameplay
method without callers outside tests is not a capability; `UPROPERTY(Config)`
without a reader is a dead balance value; `OnComponentHit` never fires without
`SetNotifyRigidBodyCollision(true)`; writes to replicated state require
`HasAuthority()`.

<a id="media-pipelines"></a>
### Media pipelines

Offline audio/video pipelines: FFmpeg's `alimiter` re-normalises to 0 dB
unless auto-level is disabled; generated TTS audio needs a hard duration
sanity check before it reaches the mix; stream order and language metadata
are verified after muxing; PowerShell `Start-Process -ArgumentList` joins
arguments into one string, so free text with spaces needs explicit quoting.
References: <https://ffmpeg.org/ffmpeg-filters.html#alimiter>,
<https://learn.microsoft.com/powershell/module/microsoft.powershell.management/start-process>.

<a id="python-authentication"></a>
### Python authentication

`hmac.compare_digest` and `secrets.compare_digest` only accept ASCII when
passed `str` values. A Unicode password, including `ß`, raises `TypeError`.
Compare UTF-8 bytes on both sides; do not accidentally replace the constant-time
comparison with regular string equality. The check deliberately flags only
password-like inputs and explicit non-ASCII literals: unrelated ASCII-only
HMAC hex digests are legitimate. The heuristic is advisory because variable
names alone cannot prove the accepted character set.
Reference: <https://docs.python.org/3/library/hmac.html#hmac.compare_digest>.

<a id="python-finalized-archives"></a>
### Python finalized archives

Finish and close every ZIP writer before opening the final artifact separately
in read mode for CRC validation, hashing or publication. An actual Windows
CPython packaging run reported a CRC failure inside an append-mode context;
the same completed file passed when reopened. Writer state is not the final
delivery artifact. Test healthy archives before isolated payload corruption.
The advisory check recognizes direct calls through imported `ZipFile` contexts
with literal modes. Dynamic modes, unknown constructors, rebinding and deferred
callbacks are unmeasured; no archive is opened and no target code is executed.
Reference: <https://docs.python.org/3/library/zipfile.html#zipfile.ZipFile.close>.

Preserve configuration bytes exactly when temporarily overriding export presets
on another OS: text-mode restoration can change line endings and invalidate the
source fingerprint. Restore the original bytes and compare source hashes after
the build. Godot release templates may silently ignore editor-only or extended
CLI arguments such as `--script`. Inspect packaged resources with a compatible
editor via `--main-pack`; exercise the actual exported binary separately through
its supported application flow and demand a positive, named result.
Reference: <https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html>.

### Public service readiness and scoped credentials

Cloudflare account-owned tokens use the account token verification endpoint;
failure at the user-token endpoint alone does not establish invalid credentials.
Verify the intended account, exact zone, actual provider error and resource
scope before changes. Do not expand permissions from a generic 403 or an active
token status. Public readiness probes need an honest application User-Agent;
library defaults can receive Cloudflare1010 before reaching the origin. Preserve
zone protections and distinguish that rejection from a disconnected tunnel.
These are live integration requirements, not inferred static source rules.
References: <https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/>,
<https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1010/>.

Readiness notifications should bind the actual server instance to finalized
download hashes and the endpoint embedded in the delivered clients. DNS, an
enabled unit and a reachable page are separate observations. Persist duplicate
suppression only after provider acknowledgement; a crash between send and state
write still permits a repeat. Container restart, tunnel reconnect and host cold
boot remain distinct proofs. No generic source scan proves those live states.

<a id="python-regex"></a>
### Python regex

Python's `re` backtracks. Under `re.MULTILINE` every line start is a match
start, and `\s` also matches newlines: `^\s*` at each line of a blank-line run
scans to the end of the run before it fails — quadratic time. A gate that reads
foreign repositories then hangs on one file full of blank lines. Measured on
this repository: 40 KB of blank lines cost 2.0 s per pattern, 80 KB 8.1 s;
`^[ \t]*` cost 0.00 s. After `^`, allow horizontal whitespace only. The check
judges literal patterns with a visible multiline flag (`re.M`, `re.MULTILINE`
or a leading `(?m)`); patterns built at runtime are not measured.

A repeated group that accepts whitespace at **both** edges is worse: in
`(?:\s*a\s*)+;` the whitespace between two iterations may belong to the end of
one or the start of the next. Once the rest of the pattern fails, `re` tries
every split — exponential time. Observed in this repository: a `switch` pattern
of this shape hung on a Swift file with a few dozen branches. Keep whitespace at
one edge and move the other in front of the group: `\s*(?:a\s*)+;`. Replacing
`\s*` by `[ \t]*` does not help here. The check reports unbounded repetitions
whose two edges accept the same whitespace in variable amount; atomic groups and
possessive quantifiers (Python 3.11+) are safe. A group at the very end of the
pattern cannot fail afterwards and is reported for `re.fullmatch` only.
Reference: <https://docs.python.org/3/library/re.html#re.MULTILINE>.

<a id="long-running-python-services"></a>
### Long-running Python services

APScheduler drops jobs that are more than `misfire_grace_time` late (default
1 s); `httpx` logs full request URLs at INFO, which include Telegram bot
tokens; Yahoo's chart API can return the latest daily bar with `close=None`;
retry loops must not repeat non-idempotent requests (POST/PUT) after a
timeout; exchange-rate lookups must not fall back silently to a hard-coded
number. References:
<https://apscheduler.readthedocs.io/en/3.x/userguide.html#missed-job-executions-and-coalescing>,
<https://www.python-httpx.org/logging/>.


<a id="server-only-boundary"></a>
### Server-only boundary

Keep proprietary prompts, ranking rules, provider orchestration and credentials
behind a server endpoint. Browser code can be downloaded and inspected;
minification and removing source maps are not a secrecy boundary. Declare
private JS/TS modules with a standalone `// @server-only` comment or a
`*.server.ts/js` filename. Public API shapes and rendering remain shareable.
The offline gate follows local imports, re-exports, literal dynamic imports
and `new URL(..., import.meta.url)` worker references from HTML module entries.
Pure type imports are excluded. Framework entrypoints, custom aliases and
computed imports require a real bundler gate; unmeasured is not success.

Reject private modules during the actual frontend build too. Serving only
built static assets prevents source directories from becoming public. Server
responses must expose only necessary results and must not log or cache
applicant bodies. Select Edge or regional Functions using their actual CPU,
SDK, timeout and data-processing constraints. An endpoint can still be
queried and its behaviour reproduced; this is not complete copycat protection.
References: <https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules>,
<https://docs.netlify.com/build/edge-functions/api/>,
<https://docs.netlify.com/build/edge-functions/limits/>.

<a id="browser-supabase-remote-dev"></a>
### Browser-Supabase im Remote-Dev-Modus

Wenn ein Vite-Frontend über einen externen Dev-Host erreichbar ist, wird
`VITE_SUPABASE_URL` vom Browser des Besuchers verwendet. `127.0.0.1` und
`localhost` zeigen dort auf dessen Gerät, nicht auf den VPS. Bei gemeinsam
genutzten lokalen Supabase-Ports kann das zu einem fremden Projekt oder zu
einem nicht erreichbaren Auth-Dienst führen. Eine explizite externe
`server.allowedHosts`-Liste zusammen mit einer Loopback-Supabase-URL ist
deshalb ein Konfigurationsfehler. Die Regel liest statische Dev-Env-Dateien
nach Vite-Priorität; Prozessvariablen, Proxys und die tatsächlich laufende
Supabase-Instanz bleiben Laufzeitprüfungen. OAuth-Redirects müssen für die
erreichbare Frontend-URL separat freigeschaltet und im Browser geprüft werden.
Referenzen: <https://vite.dev/guide/env-and-mode.html>,
<https://vite.dev/config/server-options.html#server-allowedhosts>,
<https://supabase.com/docs/guides/auth/redirect-urls>.

<a id="rest-mock-select"></a>
### REST-Attrappe ohne select-Projektion

Ein Browser-Prüfstand, der PostgREST-Aufrufe (`/rest/v1/…`) abfängt und mit
Beispielzeilen beantwortet, muss auf die Spalten aus `select=` projizieren.
Liefert er immer volle Zeilen, ist er großzügiger als der echte Server: eine
Seite, die eine Spalte liest, die ihre Abfrage nicht selektiert, sieht im
Prüfstand gesund aus und bekommt in Produktion `undefined`. Belegt am
06.10.2026 in einer Web-App: eine Auswertungsseite meldete immer „Profilwert
fehlt", eine zweite immer „Erinnerungen aus", und ein Bearbeiten-Formular
löschte beim Speichern Verknüpfungen, Beschreibung und Tags — alle drei lasen
aus den Vorschauspalten der Listenansicht, und alle Browser-Gates waren grün.
Erst die Projektion im Prüfstand machte die drei rot. Der Check misst nur,
ob `select` überhaupt ausgewertet wird, nicht ob die Projektion Aliasse und
Einbettungen richtig behandelt.
Referenzen: <https://postgrest.org/en/stable/references/api/tables_views.html#vertical-filtering>.

<a id="capacitor-oauth-native-return"></a>
### Anbieter-Anmeldung in der Capacitor-Hülle

In der App-Hülle ist die Seite `capacitor://localhost`. Ein `redirectTo` aus
`location.origin` kennt Supabase nicht und fällt **still** auf die Site URL
zurück: der Nutzer landet nach der Google-Anmeldung in Safari auf der
Webseite statt angemeldet in der App (belegt am 07.10.2026, Merkma). Die Regel
meldet in einem Capacitor-Projekt `signInWithOAuth` ohne `skipBrowserRedirect`
im Code, und — wo eine iOS-Hülle existiert — einen nativen Rücksprung ohne
`CFBundleURLSchemes` in der Info.plist. Kopien des Web-Stands unter `ios/` und
`android/` zählen nicht. Nicht offline messbar ist, ob die Rücksprungadresse
in Supabase unter *Redirect URLs* steht; fehlt sie, ist das Bild dasselbe — die
App öffnet nach der Anmeldung die Startseite im Browserfenster.

<a id="capacitor-display-name-build-setting"></a>
### Anzeigename in Capacitor-Projekten als Build-Einstellung

Das Capacitor-Template liest den Anzeigenamen in der `Info.plist` aus einer
Build-Einstellung. Fehlt `INFOPLIST_KEY_CFBundleDisplayName` im App-Target, wird
der Name leer oder der technische Produktname angezeigt, ohne dass ein Build
fehlschlägt. Die Regel `apple.release.capacitor_display_name_setting_missing`
prüft je App-Target der `project.pbxproj`, ob die Einstellung gesetzt ist; eine
Datei-weite Suche würde ein anderes Target als Beleg zählen.

<a id="store-export-cloud-signing"></a>
### Store-Export mit automatischer Signierung

`xcodebuild -exportArchive` mit `signingStyle automatic` und
`-authenticationKeyPath` verlangt cloud-verwaltete Distribution-Zertifikate. Darf
der API-Schlüssel diese nicht nutzen, scheitert der Export erst nach dem
kompletten Archiv („Cloud signing permission error“). Die Regel
`apple.store_export_cloud_signing` warnt bei Skripten, die beides kombinieren.
Es bleibt eine Warnung: ein Schlüssel mit Admin-Rolle darf cloud-signieren.
Abhilfe: manuell mit lokalem „Apple Distribution“-Zertifikat und per API
angelegtem `IOS_APP_STORE`-Profil exportieren; der Schlüssel lädt nur hoch.

<a id="capacitor-plugin-thenable"></a>
### Capacitor-Plugin als Promise-Ergebnis

`registerPlugin` liefert einen Proxy, der auf jeden Namen eine Methode
antwortet — auch auf `then`. Gibt eine async-Funktion oder ein `.then` das
Plugin selbst zurück, hält JavaScript es für ein Promise, ruft `then` als
native Methode auf und wartet für immer: kein Fehler, kein Log. Belegt am
07.10.2026 (Merkma): ein Sitzungsspeicher über `@capacitor/preferences`, die
App blieb am Gerät leer in der Hintergrundfarbe, alle Tests grün, weil die
Plugin-Attrappen schlichte Objekte waren. Die Regel warnt bei einer
async-Pfeilfunktion, deren Rumpf ein Feld einer erwarteten Plugin-Sammlung ist,
und bei `.then(… => registerPlugin(…))`. Abhilfe: die Sammlung zurückgeben und
erst nach dem `await` aufs Plugin zugreifen; Attrappen als Proxy bauen, der
auch auf `then` antwortet.

<a id="required-reason-api"></a>
### Required-Reason-API ohne Erklärung im Datenschutz-Manifest

App Store Connect lehnt einen iOS-Upload ab (ITMS-91053), wenn Code im Binary
`UserDefaults`, Datei-Zeitstempel, die Systemstartzeit oder den freien
Speicher abfragt und kein `PrivacyInfo.xcprivacy` die Kategorie mit Grund
erklärt. Belegt am 07.10.2026 (Merkma): `@capacitor/preferences` speichert über
`UserDefaults` und bringt kein Manifest mit; der Xcode-Build ist grün, der
Fehler käme erst beim Upload. Die Regel misst je Quellgruppe — der eigene
Swift-Code und jedes lokale Swift-Paket aus einer `Package.swift`, auch unter
`node_modules` — ob das Paket-Manifest oder das App-Manifest die Kategorie
nennt, und ob das App-Manifest im Xcode-Projekt steht. Fehlt ein lokales Paket
auf der Platte, ist es nicht gemessen; reine macOS-Apps ebenfalls, dort
verlangt Apple die Erklärung beim Upload nicht.

<a id="supabase-email-login-smtp"></a>
### Mail-Anmeldung ohne eigenen SMTP

Ohne eigenen SMTP verschickt Supabase Anmelde- und Bestätigungsmails über
den eingebauten Dienst: 2 Mails pro Stunde, und nur an Adressen aus dem
eigenen Supabase-Team; jede andere Adresse scheitert mit „Email address not
authorized". Supabase nennt ihn ausdrücklich „not meant for production use".
Ein Mail-Login-Formular für Fremde ist damit ein Versprechen ohne Zustellung.
Die Regel meldet `signInWithOtp({ email })` im Code, solange
`supabase/config.toml` keinen nichtleeren Host in einem aktiven `[auth.email.smtp]`
trägt. `enabled=true` allein ist kein Versandnachweis. TOML-Kommentare werden
geparst; ungültiges TOML oder falsche Feldtypen bleiben ungemessen. Ein nur im
Dashboard gesetzter SMTP ist offline nicht sichtbar — deshalb Warnung, nicht
harter Fehler. Vor einer Änderung Remote-SMTP lesend prüfen; ein fehlender lokaler
Abschnitt beweist keinen defekten Live-Login. Eigener Versand braucht eine eigene, per DNS bestätigte
Domain; eine geliehene Plattform-Subdomain (`*.netlify.app`) lässt sich bei
Mailanbietern nicht bestätigen. Supabase-Auth-Limits und Providerkontingent sind
getrennt: eigener SMTP hebt ein niedriges Auth-Limit nicht automatisch auf.
DNS/Scope, Auth-Limit, Zustellung, echter Login und Mailbranding separat live
prüfen; Secrets nicht in Konfiguration oder Testfixtures committen.
Referenz: <https://supabase.com/docs/guides/auth/auth-smtp>.


<a id="postgrest-conflict-codes"></a>
### PostgREST application conflict codes

Use a custom application error such as SQLSTATE `PT409` for an expected
optimistic revision mismatch. Do not report a business conflict as PostgreSQL
`40001` (serialization failure): PostgREST may retry a real transaction failure,
and affected PostgREST 14 versions can repeat custom `40001` raises indefinitely.
Check the actual deployed version and the HTTP result of a real stale revision
request. Preserve applied migration history; replace the function in a new
migration. A later function definition can supersede an old error code, so a
text hit in historical SQL alone is not an active defect.

References: <https://supabase.com/docs/guides/troubleshooting/high-cpu-and-infinite-transaction-retries-when-using-custom-error-codes-in-rpc-functions-77326b>,
<https://postgrest.org/en/v14/references/errors.html>.


<a id="chat-viewport-budget"></a>
### Chat workspace and viewport budget

For a conversation workspace, keep session navigation separate from the
scrolling transcript and anchor the composer to the bottom of its own panel.
Measure the empty composer and a real populated conversation at desktop,
narrow and low-height viewports. Count fully visible messages and compare the
usable transcript height before and after a layout change; a clean overflow
audit alone does not establish a useful conversation view. A jump-to-latest
control should not enlarge the composer while the user reads older messages.

With `field-sizing: content`, placeholder text can determine the empty
textarea's height, and `rows` is not a height guarantee. Keep placeholders
short, constrain growth and verify the actual rendered field in browsers with
and without native support. Presentation density should adjust text and gaps
without shrinking actionable touch targets or disabling browser zoom.

For a mobile navigation dialog, keep its close control reachable while its
content scrolls. Use native modal focus containment and verify Escape and
focus return. A scrollability checker must consider both the dialog root and
its descendants: a root with `overflow-y: auto` can be healthy even when no
child scrolls. Prove reachability by scrolling, not by CSS presence alone.
These are runtime and usability checks; no general static PASS is implied.

References: <https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/field-sizing>,
<https://www.w3.org/WAI/WCAG21/Understanding/reflow>,
<https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/>.

<a id="continuous-career-chat"></a>
### Continuous chat, durable derived views and model approval

Profile readiness is a domain result, not the end of a conversation. In a
chat-led product, keep the composer available alongside profile and job
results; do not couple its mount state to a completed questionnaire or a
profile-review step. Source-backed profile fields can be read-only results,
with corrections made through the conversation. Check the actual profile
and result states, not just the initial empty chat. An explicitly labelled
offline questionnaire does not establish reactive AI quality.

When the server commits verified facts before HTTP delivery, a disconnected
browser may miss response callbacks. Derive the displayed profile from the
persisted facts again on restore, and invalidate a search confirmation if
it refers to a different profile. Saving the transcript alone does not prove
that every derived view is current. Live-provider disconnect and correction
behaviour still requires a real permitted provider run; no static PASS is
implied by this guidance.

Enforce an explicit model ceiling in provider dispatch, not only in an
example environment file or documentation shortlist. A configured key and
processing flag do not approve an arbitrary model. A paid evaluation must
name its selected models: expanding a catalogue must not silently expand
the number or cost of requests. Validate the allow/deny policy locally with
known model identifiers before any paid call. Model approval is distinct
from a measured money limit, model quality and provider/account access.

A DOM-only click checker can miss a working file download. Observe the real
browser download event and verify its contents before classifying the
control as unwired. Likewise, wait for the actual application/editor before
layout or design measurement; a clean loading spinner is no app audit.

For flat locale catalogues, a template value containing a central brand does
not make the object keys dynamic. The parity scanner can read plain templates
and simple member substitutions without resolving or executing values.
Interpolation calls, nested templates, spreads and computed keys still remain
unmeasured. Validate a real intact catalogue before independently removing or
adding a key; compiling the application remains a separate gate.

For a private Node service, verify its working directory, actual startup command
and proxy target before restarting only that unit. An environment file read at
startup is not hot reloaded. Keep keys out of status output; report only their
presence, model selection and processing approval. Node-added environment
values need not appear in `/proc/PID/environ`, so their absence there is not proof
of failed loading. Verify the same start path and the running status endpoint.
HTTP 200 and an enabled AI flag prove configuration/readiness, not account/model
access, actual inference, charges, stored answers or consent. Keep the service
running at handover unless stopping it was explicitly requested.

References: <https://developers.openai.com/api/docs/guides/function-calling>,
<https://playwright.dev/docs/downloads>,
<https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Template_literals>,
<https://nodejs.org/api/cli.html#--env-filefile>,
<https://man7.org/linux/man-pages/man5/proc_pid_environ.5.html>.

### Anchored selection controls inside modal navigation

A native HTML select can open an operating-system menu centered on its
selected item and overlap its trigger. Styling the select does not reliably
control that menu's placement. When a product requires below-trigger placement,
use a verified selection widget with an explicit popup anchor. Native popovers
enter the top layer, including inside a modal dialog; reset their default
centering (`inset` and `margin`) before setting trigger-relative coordinates.
A body portal can instead be inert or hidden beneath the modal.

Measure the actual open list against the trigger in multiple browser engines
and low-height layouts. When bringing a trigger into view before opening,
queued container scroll events must not immediately dismiss the new popup.
Follow its anchor on scroll and limit list height to the remaining viewport.
Check Escape closes the list before the parent dialog, browsing options does not commit,
selection persists, outside dismissal works, and keyboard focus returns.
Preserve touch target sizes while reducing typography and padding. The job-search
Chromium/WebKit regression covers three real controls at four viewport sizes,
with no fabricated applicant content or provider responses. Physical devices
and assistive technology still require their own checks; an offline source
scan cannot prove placement or screen-reader interoperability.

References: <https://www.w3.org/WAI/ARIA/apg/patterns/combobox/examples/combobox-select-only/>,
<https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover>.

### Chat readiness, saved vacancies and evidence-backed documents

Do not advance a fixed questionnaire regardless of an answer and then imply a
personal analysis. With an unavailable provider, allow unsent drafts and real
source browsing, but disable submission that would imitate a model reply. Test
blank and whitespace input, old-history restoration and visible readiness using
the actual browser. Greetings and nonspecific answers are not profile facts.
Explore concrete hobbies and projects without equating interest with a credential
or a wish to monetise it. Provider quality remains a real-data acceptance gate.

A saved vacancy needs a durable snapshot of actual publisher metadata. Keep its
identity separate from current query results. Mark it missing only after a
successful complete publisher feed; failure, truncation and an unknown source
mean unknown availability. Show the check time. URL/content deduplication must
preserve publisher IDs as aliases and must not merge solely on a shared title.

Document generation belongs behind authentication and existing RLS. Flush the
actual source state before inference, persist the verified result before HTTP
delivery and use compare-and-swap before applying it. Retry reuse must revalidate
stored outputs against the actual sources. A revision acknowledgement should
update only the revision through a functional state update; replacing an entire
stale snapshot can discard newly applied fields. Literal quote and quantity
checks do not prove semantic truth. Require personal review and distinguish a
technical PDF/DOCX rendering gate from an actual applicant/provider gate. Use an
array-buffer DOCX output in browsers, not a Node-buffer contract.

Builds served to active chat users must retain older hashed lazy chunks and
publish the new index only after its assets exist. Stage the complete build,
copy assets, then atomically replace the entry page. Checking only the new page
does not prove that an already open client can still fetch its dependencies.
Measured locally: the previously served entry JS/CSS remained HTTP200 across a
new staged build. Input preservation during arbitrary browser/OS eviction still
needs the separate durable-draft gates.

References: <https://github.com/lever/postings-api>,
<https://docs.greenhouse.io/job-board.html>,
<https://web.arbeitsagentur.de/bildung/bewerbung/anschreiben>,
<https://developers.openai.com/api/docs/guides/structured-outputs>.

When validating a source-bound transcript, reject whitespace-only messages
without trimming or rewriting earlier assistant/source text. A transform can
change a preserved literal quote or make a server equality/CAS check reject its
own saved message. Canonicalise only the newly submitted editor input; validate
existing history without mutation. This is code-path guidance, not a measured
live-provider result.

A successful service restart is not HTTP readiness. A real private proxy returned
502 immediately after restart, then 200 from the unchanged status endpoint once
the application was listening. Wait for a successful read-only readiness probe
before running API/browser gates; do not classify that initial transport failure
as a provider, feed or application-contract failure.

<a id="animated-glb-models"></a>
## Animated GLB models

A generator wrote every rigid sheet of a figure as its own mesh node: 303
animated mesh nodes and 668 draw calls for one model. One skinned mesh with one
joint per rigid part (weight 1) and one primitive per material drew the same
triangles in 9 calls. `assets.glb_animated_unskinned_parts` reports a GLB with
more than 64 animated mesh nodes without a skin. Static scenes are not reported.
A moving parent with many static mesh children is not covered.

Move a constant animation track into the rest pose only if it exists in every
clip with the same value. Otherwise the old pose remains after a clip change.

<a id="linux-host-preflight"></a>
## Linux host preflight

For a new VPS, inspect the actual OS, virtualization, disk, memory, package
state and network device permissions. A distribution version is not proof of
a private kernel or Docker support. An existing `/dev/net/tun` is not proof
that a VPN can create its interface. Test the VPN and a real container.

The reproduced tzdata defect is narrow: `/etc/localtime` pointed to
`/usr/share/zoneinfo/Host` while `/etc/timezone` said `Etc/UTC`. Debconf derived
`Host` and failed with code 10 on the absent `tzdata/Zones/Host` template.
Capture link and registered template names explicitly using
`scripts/collect_host_snapshot.py`; `linux.tzdata_host_timezone` reads that
versioned JSON offline. Unavailable fields, unsupported schemas and partial
snapshots remain unmeasured. A registered custom Host template is allowed.
Other timezone aliases, remote freshness and complete package health are
outside this rule's measurement. Never infer provider restrictions from a
generic dpkg exit code.

The reusable [1blu/OpenVZ setup procedure](operations/1blu-vps.md) includes
missing curl, locale fallback, targeted tzdata diagnosis, a reversible link
repair, Tailnet/OpenSSH bootstrap and verification of public firewall closure.
Keep normal OpenSSH over a Tailnet separate from the optional Tailscale SSH
server. Verify the host fingerprint using the user's console before trusting
a keyscan; private client keys require restrictive file permissions. Protect
remote access changes with a timed rollback and cancel it only after a fresh
connection and external probes succeed. Docker-published ports need their own
verification because they can bypass ufw. Snapshot and static gates do not
prove provider permissions, recovery-console access, backup restoration or
the application's production readiness.

References: <https://manpages.debian.org/testing/debconf-doc/debconf-devel.7.en.html>,
<https://tailscale.com/docs/reference/ssh-over-tailscale>,
<https://docs.docker.com/engine/install/ubuntu/>.

### Declared Godot button minima and runtime touch targets

The mobile button check inspects explicit positive scene minima below 80
logical units in a 1080-wide portrait project. This is a bounded static risk
indicator, not a measurement of the resulting hit region. Container growth,
font metrics, stretch and density remain runtime inputs. Do not recommend
96–120 logical units as a universal platform minimum. Measure iOS regions
in points (44×44), Android regions in dp (48×48), and browser regions separately
in CSS pixels. Assign scene files to their nearest project; neighboring and
nested desktop projects must not inherit another project's mobile setting.
Use source-bound runtime receipts and isolated width/height mutations for
actual scaled targets, layout reachability and input routing.

References: [Apple Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons),
[Android touch targets](https://support.google.com/accessibility/android/answer/7101858),
[Godot resolutions](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html).

Explicit `MIN/MAX_TOUCH_SIZE/WIDTH/HEIGHT` constants express UI geometry, not
gameplay balance. Excluding them from balance advisories does not prove their
actual runtime hit regions. Health and touch damage constants remain covered.

## Godot menus and advertising evidence (2026-10-06)

- Input-dependent return focus, non-overlapping pause weapon summaries, refreshed weapon levels/evolutions, zero-value menu records and interruption-safe event banners require actual-engine project contracts. Each regression needs its own isolated defect after a healthy run; static source presence alone cannot prove display or pointer behavior.
- `i18n.catalog_key_parity` additionally reads configured CSV catalogs and bounded literal references; dynamic keys remain outside its measured scope. Catalog import freshness and dynamic translation keys require runtime proof.
- Advertising consent UI, a loaded rewarded video, its earned-reward callback, provider app readiness and store publication are separate facts. Local gates cannot certify provider inventory or account approval. Test ads on registered devices verify the native flow; do not substitute mock rewards for native SDK proof.
- Primary references checked 2026-10-06: https://developers.google.com/admob/ios/test-ads and https://support.google.com/admob/answer/10564477 and https://support.google.com/admob/answer/14538460 .

### Native simulator and binary architecture evidence

XCFramework names/metadata are claims; compare them with actual Mach-O/archive
CPU slices. The explicit [architecture companion tool](operations/xcframework-architectures.md)
preserves inventory exclusions and size limits, reports gaps as unmeasured and
is not run by the ordinary scanner. Its healthy actual archive precedes one
isolated metadata defect. CPU coverage is not platform or ABI compatibility.

Build, installation, stable visible start, interaction and screenshots need
separate evidence. Bound every remote operation, re-resolve XCTest containers
on runner restart, require sequence-bound acknowledgements and foreground app
state, and retain actual screenshots as XCTest attachments. Inspect every image;
a Home screen or a game-over image cannot satisfy a gameplay scene. Real input
and in-app locale changes must produce the photographed state. Preserve original
pixels and hashes; no synthetic saves, invisible achievements or device claims.

A compiler or silent-audio workaround used only in an isolated capture copy
must be described as such; it does not authorize or establish a production fix.
A process ID, successful SSH exit or compiled runner is not an executed case.
Shared simulator/service restarts require explicit permission. Native startup,
audio, GPU and device performance remain runtime evidence, not guessed rules.

### Godot: eigenes Startlogo und Menürückkehr (06.10.2026)

- Für bestehende und neue Godot-Spiele eigene Branding-Assets verwenden: Engine-Boot-Splash, Web-Shell und nativer iOS-Launch-Screen getrennt konfigurieren und im finalen Export prüfen. Eine Boot-Splash-Einstellung allein belegt keinen angepassten nativen Launch-Screen. Bestehende Originale verwenden; keine künstliche Startverzögerung.
- Logo und Hintergrund aus dem Spiel übernehmen. Native Launch-Storyboards sind statisch; echte Fortschritte erst in der Engine per ResourceLoader bzw. im Web per Engine.onProgress anzeigen. Unbekannte Gesamtgröße bleibt unbestimmt. Fehlerzustände lokalisieren, sichtbaren Balken bei Fehler beenden; PWA muss zusätzliche Branding-Dateien offline cachen.
- Eingabemodus über Szenenwechsel zentral erhalten. Nach Zurück/Schließen bei Touch/Maus Fokus freigeben, bei Tastatur/Controller passenden Einstieg wieder fokussieren. Gewählte Tabs behalten ihre Auswahl. Mausbewegung allein ist kein Moduswechsel, Controllerrauschen ignorieren.
- Fokus nicht während eines gehaltenen Pointer-Klicks entfernen: Das kann die BaseButton-Aktivierung vor dem Loslassen abbrechen. Nach Loslassen/deferiert freigeben. Alle Untermenüs, modalen Ansichten und Dropdown-Rückkehr prüfen, nicht nur Einstellungen.
- Ruttla: Laufzeitverträge mit tatsächlichen Quellen, positiven Checkzahlen und vollständigen Fällen binden. Erst Gesundlauf, danach isoliert Pointer-Fokus, fehlenden Tastaturfokus, verlorenen Rückkehrpunkt und fehlende Sprachpersistenz sabotieren. Nativen Logo-Rückfall, simulierten Launch-Fortschritt und veraltete Bilddateien einzeln ablehnen. Ein Regex über grab_focus allein beweist keine korrekte Eingabekette; ohne Engine-/Gerätenachweis explizit ungemessen lassen.
- Primärquellen: https://docs.godotengine.org/en/stable/tutorials/platform/web/customizing_html5_shell.html ; https://docs.godotengine.org/en/stable/classes/class_resourceloader.html ; https://developer.apple.com/design/human-interface-guidelines/launching

- Godot boot regression: a cached threaded resource may already be loaded inside `_ready()`. Defer the scene transition until the parent finishes adding children. Bind a cached-resource engine probe and reject parent-busy/remove-child errors even if the next menu is visible.

### Vollständige Godot-Downloads in Cloud-Builds (06.10.2026)

HTTP 200 und vorhandene Dateigröße beweisen keinen vollständigen Download. Ein belegter macOS-Editor-Download war 33.490 Bytes kürzer als das offizielle Release-Asset; die unveränderte SHA256-Pin-Prüfung lehnte ihn korrekt ab. Nach ausgeschöpften urllib-Retries kann ein unabhängiger curl-Client mit GET, HTTP/1.1, begrenzten Retries/Timeouts und Datei-Ausgabe einspringen. Vor atomarer Übernahme weiterhin exakt denselben offiziellen Digest prüfen; Teilantworten, Transportfehler und falsche Prüfsummen einzeln sabotieren. Keine Prüfsumme an einen kaputten Download anpassen. Reale macOS- und vollständige Cloud-Aktions-/Verteilungsprüfung bleiben eigene Nachweise.

## Method-level MainActor

For observable-state mutation checks, an immediately preceding method-level
`@MainActor` is valid isolation, including intervening attributes and access
modifiers. An annotation on a neighbouring member is not isolation for the
current method. Healthy controls and isolated attribute-removal/neighbor probes
cover this distinction; compiler and platform execution remain separate evidence.

<a id="supabase-server-fields"></a>
### Server-Felder: INSERT zählt mit, ohne Ausnahme

Ein BEFORE-UPDATE-Trigger, der Abo- oder Zahlfelder vor Clients schützt, lässt das
Anlegen offen: wer per INSERT-Policy eine eigene Zeile anlegen darf, setzt die Felder
mit. Der Schutz gehört deshalb zusätzlich in einen BEFORE-INSERT-Trigger, der für
Clients **immer** Grundwerte setzt. Eine Ausnahme „Zeile gibt es schon“
(`IF EXISTS (… = NEW.id) THEN RETURN NEW`) ist ein Zeitfenster zwischen Prüfung und
Einfügen; den Upsert-Fall löst stattdessen ein UPDATE-Schutz, der die alten Werte
still festhält, statt zu werfen. Belegt am 20.10.2026 (Vylea Mig 135, Commit-
Sicherheitsprüfung). Regel: `sql.trigger_skip_if_row_exists` (Warnung).

<a id="supabase-webhook-verify-jwt"></a>
### Edge Function ohne verify_jwt

`verify_jwt = false` ist für Webhooks fremder Dienste nötig (sie senden kein
Supabase-JWT), aber nur zulässig, wenn die Funktion die Echtheit selbst prüft:
signierter JWS (Apple), OIDC-Token über JWKS (Google Pub/Sub) oder Webhook-HMAC.
Belegt am 20.10.2026 (Vylea): die Play-Funktion prüfte nichts und wäre anonym
auslösbar gewesen. Regel: `supabase.verify_jwt_off_without_signature_check` liest
`config.toml` und den Quelltext der Funktion; fehlender Quelltext ist ein Befund.


<a id="local-swift-package-prerequisites"></a>
## Local Swift package prerequisites

A SwiftPM local dependency with a literal `.package(path:)` or
`.package(name:path:)` needs a `Package.swift` at that location before Xcode
resolves the graph. Capacitor plugins often live in ignored `node_modules`;
a fresh checkout needs `npm ci` and `cap sync` before opening Xcode. Installing
dependencies in a build phase is too late when resolution already fails.
The offline rule checks direct literal paths in inventoried manifests only.
Computed/interpolated paths, external paths and symlinks outside the checkout
are unmeasured. File existence is not manifest validity, graph resolution,
remote repository access, a successful build or a device launch. Healthy
installed packages precede isolated missing-directory/manifest probes.

<a id="unmeasured-needs-a-cause"></a>
## "Not measured" needs a cause

A runner that turns an abort into "not measured" must say why. A bare
`catch {}` or `except Exception:` that reports unmeasured hides whether the
database, the network, a missing tool or a real defect stopped the run, and
the next attempt repeats the guess. Bind the error and report a safe cause:
step label, first SQL `ERROR` line or error class — never the command line or
secrets. Rule: `gate.unmeasured_without_cause` (warning).

<a id="supabase-migrations-cli-chain"></a>
## Supabase migrations follow the CLI chain

`supabase db reset/push` only applies files named `<digits>_name.sql`; other
names (`048b_…`, diagnostics, verify scripts) are skipped silently, and two
files with the same version break the migration history. The CLI wraps every
file in one transaction and writes the history entry afterwards, so a
top-level `COMMIT`/`ABORT` inside a migration leaves a half-applied state or a
rolled-back file recorded as applied. `BEGIN`/`END` inside `$$` bodies and `DO`
blocks is PL/pgSQL and not counted. Rules: `sql.migration_name_not_cli`,
`sql.migration_transaction_control` (errors).

<a id="bottom-bar-safe-area"></a>
## Fixed bottom bars and the safe area

A fixed bottom tab bar that pads the full `env(safe-area-inset-bottom)` shows
an empty band below its items on devices with a home indicator. Put the spacing
into the items and reduce the inset, e.g.
`calc(4px + max(env(safe-area-inset-bottom, 0px) - 16px, 0px))`; full insets
stay correct for content that is not fixed to the bottom. Rule:
`web.bottom_bar_full_safe_area_padding` (warning).

<a id="safe-area-ownership"></a>
## Safe-area ownership

Give a physical safe-area inset one spacing owner. A responsive dock can already
include `env(safe-area-inset-bottom)` in its margin shorthand; adding it again to
`padding-bottom` expands the empty band below its controls. Warning
`web.safe_area_margin_padding_doubled` checks both spacing families on the same
physical side within one CSS declaration block. It handles one-to-four-value
shorthands, local declaration order, `!important`, direct `env`, positive `calc`
sums and `max` wrappers. Comments, strings and different selectors are separate.

This is a source advisory, not a layout verdict. Cross-block cascade, custom
properties, logical properties, subtraction, scaling, min/clamp, CSS-in-JS,
Tailwind and native scroll-inset ownership are outside the measured scope.
No measurable subject is UNMEASURED. Do not blindly zero/reduce safe areas: test
the actual header/dock around the notch and home indicator in the real WebView.
References: [CSS environment insets](https://www.w3.org/TR/css-env-1/#safe-area-insets),
[CSS box model](https://www.w3.org/TR/css-box-3/#box-model).

App-wide device authentication, preserved TAN sessions, platform-specific PIN
options, immediate disclosure-state persistence, append-only definitions import
and credential storage need explicit app contracts and runtime/compiler tests.
Bind those sources and named cases through `quality.contract_runtime_evidence`;
do not turn product-specific choices into universal regex failures. A stale,
missing or failed receipt is not current evidence. Fake-native browser transport
does not prove LocalAuthentication, Keychain or CloudKit behavior.

Repeatable verification: `python3 scripts/verify-safe-area.py --output-root build/qa --target /path/to/app`.
It runs healthy controls before isolated defects, repository gates and an optional
read-only source control; it never executes or builds the target application.
The output directory is an explicit CLI parameter; logs go into a new unique
subdirectory. Literal rule titles are metadata, not reads from ignored artifacts;
`gate.reads_from_gitignored_artifact` preserves actual reads after those titles.
Docstrings and literal finding messages/fixes are metadata too. A local literal
title is exempt only when all its uses are result-title arguments; `read(title)`
keeps it visible. Calls inside metadata expressions remain executable input.
This does not infer arbitrary Python filesystem data flow: a path literal alone
is only an indicator, and output-log access must be triaged against the real
producer/consumer. Do not suppress a genuine old-artifact dependency as a writer.

<a id="capacitor-keyboard-resize"></a>
## Capacitor keyboard resize mode

With the Keyboard plugin in `resize: "native"` the WebView shrinks late and,
after the first opening, sometimes not at all, so fields end up under the
keyboard in document-scrolling layouts. Use `resize: "none"`, reserve the last
reported keyboard height at the bottom and scroll the focused field into view
after layout. Rule: `web.capacitor_keyboard_native_resize` (warning).

<a id="no-emoji-in-display-text"></a>
## No emoji in display text

Characters with an emoji presentation (including arrows and symbols that the
UI font lacks) render as colour emoji on iOS. The text variation selector
U+FE0E is not reliable there. Use an SVG icon or drop the character; developer
logs are out of scope. Rule: `web.emoji_in_display_text` (warning).

<a id="ios-input-font-16px"></a>
## Input fields need at least 16px on iOS

iOS zooms into any focused input, select or textarea whose font size is below
16px and shifts the viewport. Keep the field text at 16px or more (Tailwind
`text-base`) and put smaller captions into the label. Breakpoint-prefixed
sizes and non-text inputs such as checkboxes are not findings. Rule:
`web.ios_input_font_below_16px` (warning).

<a id="push-permission-after-interaction"></a>
## Ask for push permission after an interaction

Requesting push permission in a lifecycle hook (mount, app start) asks before
the user knows why, and iOS shows the system prompt only once. Request it from
a user action after a moment of value, optionally behind a soft primer. Rule:
`web.ios_push_prompt_on_mount` (error).

<a id="wasm-view-after-pointer"></a>
## Build WASM memory views after the call that returns the pointer

`new Float64Array(e.memory.buffer, e.alloc(n), n)` reads `memory.buffer`
before the call. If the call grows the WebAssembly memory, the buffer read
first is detached and the constructor throws a `TypeError`. Whether memory
grows depends on how full it is, so the failure shows up only in long runs.
Fetch the pointer first, or pass it to a helper that reads `buffer` inside its
body. Rule: `web.wasm_view_before_growing_call` (error).
