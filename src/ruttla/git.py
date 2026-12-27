"""Git-based changed-files selection for ``--changed-only`` (FR-005).

Git is called with argument lists only (never a shell string); every path it
returns is re-checked against the scan root.
"""

from __future__ import annotations

import os
import subprocess

from .models import ChangedFilesError


def run_local_git(root: str, *args: str, text: bool = False,
                  timeout: int = 30) -> subprocess.CompletedProcess:
    """Run a local Git read without repository redirects, hooks, filters or transports."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1",
               GIT_ALLOW_PROTOCOL="")

    def call(*command: str, as_text: bool) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-c", "core.fsmonitor=false", *command],
            env=env, stdin=subprocess.DEVNULL, capture_output=True, text=as_text, timeout=timeout,
        )

    off: list[str] = []
    if args and args[0] == "diff":
        # A worktree diff runs the clean/process commands of .gitattributes filters, and
        # those commands come from the scanned repository's own configuration.
        # Selected as raw bytes: a pattern inside git depends on the locale and misses
        # driver names that are not valid text there.
        listed = call("-C", root, "config", "--null", "--name-only", "--list", as_text=False)
        if listed.returncode != 0:
            raise subprocess.SubprocessError("Git-Konfiguration ist nicht lesbar")
        for name in sorted({key for key in listed.stdout.split(b"\0") if key.startswith(b"filter.")
                            and key.endswith((b".clean", b".process", b".required"))}):
            key = os.fsdecode(name)
            if "=" in key or "\n" in key:
                raise subprocess.SubprocessError("Git-Filtername ist nicht sicher abschaltbar")
            off += ["-c", key + ("=false" if key.endswith(".required") else "=")]
        # Submodules bring their own configuration; only their recorded commit counts.
        args = (args[0], "--ignore-submodules=dirty", *args[1:])
    return call(*off, "-C", root, *args, as_text=text)


def changed_files(scan_root: str, base: str) -> list[str]:
    """Geänderte Dateien gegen eine Basis, relativ zu ``scan_root``.

    Git gibt Namen standardmäßig relativ zur Repository-Wurzel aus. Für
    einen geprüften Unterordner würde das Befunde still wegfiltern. Darum
    wird der Pfadbereich ausdrücklich begrenzt und jeder Rückgabepfad auf
    Ausbruch aus der Prüfwurzel geprüft.
    """
    if not base or base.startswith("-") or "\0" in base:
        raise ChangedFilesError("Ungültige Git-Referenz für --changed-only.")
    try:
        top = run_local_git(scan_root, "rev-parse", "--show-toplevel", text=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ChangedFilesError(f"Git-Aufruf fehlgeschlagen: {exc}") from exc
    if top.returncode != 0:
        detail = top.stderr.strip() or "kein Git-Repository"
        raise ChangedFilesError(detail)

    repo_root = os.path.realpath(top.stdout.strip())
    root = os.path.realpath(scan_root)
    try:
        if os.path.commonpath((repo_root, root)) != repo_root:
            raise ChangedFilesError("Prüfwurzel liegt außerhalb des Git-Repositories.")
    except ValueError as exc:
        raise ChangedFilesError("Prüfwurzel und Git-Repository sind inkompatibel.") from exc

    root_rel = os.path.relpath(root, repo_root)
    pathspec = "." if root_rel == "." else root_rel.replace(os.sep, "/")
    try:
        diff = run_local_git(repo_root, "diff", "--no-ext-diff", "--no-textconv",
                             "--name-only", "-z", base, "--", pathspec)
        untracked = run_local_git(repo_root, "ls-files", "--others",
                                  "--exclude-standard", "-z", "--", pathspec)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ChangedFilesError(f"Git-Diff fehlgeschlagen: {exc}") from exc
    if diff.returncode != 0:
        detail = os.fsdecode(diff.stderr).strip() or "ungültige Git-Referenz"
        raise ChangedFilesError(detail)
    if untracked.returncode != 0:
        detail = os.fsdecode(untracked.stderr).strip() or "ungetrackte Dateien nicht ermittelbar"
        raise ChangedFilesError(detail)

    changed: set[str] = set()
    for raw in (diff.stdout + untracked.stdout).split(b"\0"):
        if not raw:
            continue
        name = os.fsdecode(raw)
        if os.path.isabs(name):
            raise ChangedFilesError(f"Git lieferte absoluten Pfad: {name}")
        candidate = os.path.abspath(os.path.join(repo_root, name))
        try:
            inside = os.path.commonpath((root, candidate)) == root
        except ValueError:
            inside = False
        if not inside:
            raise ChangedFilesError(
                f"Git-Pfad verlässt die Prüfwurzel: {name}"
            )
        changed.add(os.path.relpath(candidate, root).replace(os.sep, "/"))
    return sorted(changed)
