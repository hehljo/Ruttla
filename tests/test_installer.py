"""Run the standalone installers offline, including the real update command."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ruttla.update import CHANNEL_BASES, CHECKSUMS, MANIFEST, engine_target, package_requirement

STABLE = "a" * 40
NIGHTLY = "b" * 40
EXE = ".exe" if os.name == "nt" else ""
ASSET = f"ruttla-engine-{engine_target()}{EXE}"

# Only the child interpreters see these stubs. Keep a real venv, but skip
# ensurepip: pip.py below records the requested archive and installs local code.
SITE = r'''
import io, json, os, sys, urllib.error, urllib.request, venv
from pathlib import Path

home = Path(os.environ["HOME"])

def log(event):
    with (home / "events").open("a", encoding="utf-8") as f:
        print(event, file=f)

def audit(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise RuntimeError("offline test")
    if event == "subprocess.Popen" and "ruttla-engine" in str(args[1]):
        log("engine --version" if "--version" in args[1] else "unexpected engine call")

sys.addaudithook(audit)

def setup(self, context):
    if os.name != "nt" and (home / "powershell").exists():
        # pwsh on Unix expects the Windows venv layout in install.ps1.
        (Path(context.env_dir) / "Scripts").symlink_to("bin", target_is_directory=True)
        (Path(context.bin_path) / "python.exe").symlink_to("python")

venv.EnvBuilder._setup_pip = setup

def get(request, **kwargs):
    url = request if isinstance(request, str) else request.full_url
    log("GET " + url)
    bases = json.loads((home / "bases.json").read_text())
    for channel, base in bases.items():
        if url.startswith(base):
            path = home / channel / url[len(base):]
            if path.exists():
                return io.BytesIO(path.read_bytes())
            if (home / channel / "offline").exists():
                raise urllib.error.URLError("offline")
            status = 500 if (home / channel / "500").exists() else 404
            raise urllib.error.HTTPError(url, status, "fake release", {}, None)
    raise RuntimeError("unexpected URL: " + url)

urllib.request.urlopen = get
if sys.argv[1:2] == ["update"]:
    log(" ".join(sys.argv[1:]))
'''

PIP = r'''
import os, shutil, sys, sysconfig
from pathlib import Path
from sitecustomize import log

log("pip " + sys.argv[-1])
if sys.argv[-1] == "pip":
    sys.exit(0)
assert sys.prefix != sys.base_prefix
source = Path(os.environ["HOME"], "source").read_text(encoding="utf-8")
shutil.copytree(source, Path(sysconfig.get_path("purelib"), "ruttla"),
                ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
scripts = Path(sysconfig.get_path("scripts"))
if os.name == "nt":
    shutil.copyfile(sys.executable, scripts / "ruttla.exe")
else:
    launcher = scripts / "ruttla"
    launcher.write_text('#!/bin/sh\nexec "$RUTTLA_HOME/venv/bin/python" -m ruttla "$@"\n')
    launcher.chmod(0o755)
    if (Path(os.environ["HOME"]) / "powershell").exists() and not (scripts / "ruttla.exe").exists():
        (scripts / "ruttla.exe").symlink_to("ruttla")
'''

# Shadow the user PATH API in this process only. Never edit a Windows user's
# persistent PATH, even on a runner with PowerShell installed.
PS_RUN = r'''
class Environment {
    static [string] GetEnvironmentVariable([string]$name, [string]$target) {
        return (Join-Path $env:RUTTLA_HOME 'venv/Scripts')
    }
}
if ([Environment] -eq [System.Environment]) { throw 'User PATH is not isolated' }
Invoke-Expression (Get-Content -Raw -LiteralPath ./install.ps1)
'''


class InstallerStructureTests(unittest.TestCase):
    def test_standalone_scripts_share_the_same_resolver_and_never_load_main(self):
        sh = (ROOT / "install.sh").read_text(encoding="utf-8")
        ps = (ROOT / "install.ps1").read_text(encoding="ascii")
        for script in (sh, ps):
            self.assertNotIn("refs/heads/main", script)
        shell_code = sh.split("<<'PYTHON'\n", 1)[1].split("\nPYTHON\n", 1)[0]
        ps_code = ps.split("$ResolveRelease = @'\n", 1)[1].split("\n'@\n", 1)[0]
        self.assertEqual(shell_code, ps_code)
        # Windows PowerShell 5.1 passes embedded double quotes to python -c unescaped.
        self.assertNotIn('"', ps_code)


class InstallerCases:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.venv = self.home / "ruttla home" / "venv"
        scripts = self.venv / ("Scripts" if os.name == "nt" else "bin")
        self.installed = scripts / ("ruttla-engine" + EXE)
        self.engine = (Path(sys.executable).read_bytes() if os.name == "nt" else
                       b'#!/bin/sh\necho "fake engine"\n')
        (self.home / "sitecustomize.py").write_text(SITE, encoding="utf-8")
        (self.home / "pip.py").write_text(PIP, encoding="utf-8")
        (self.home / "source").write_text(str(ROOT / "src" / "ruttla"), encoding="utf-8")
        (self.home / "bases.json").write_text(json.dumps(CHANNEL_BASES), encoding="utf-8")
        self.stable = self.home / "stable"
        self.stable.mkdir()
        (self.home / "nightly").mkdir()
        self.release("nightly", NIGHTLY)

    def release(self, channel="stable", commit=STABLE, *, omit=None, raw=None):
        directory = self.home / channel
        if raw is None:
            raw = json.dumps({"commit": commit, "version": "1.0", "channel": channel}).encode()
        files = {MANIFEST: raw, ASSET: self.engine}
        for name, data in files.items():
            (directory / name).write_bytes(data)
        (directory / CHECKSUMS).write_text("".join(
            f"{hashlib.sha256(data).hexdigest()}  {name}\n"
            for name, data in files.items() if name != omit
        ), encoding="ascii")

    def install(self, channel="auto"):
        env = dict(os.environ, HOME=str(self.home), RUTTLA_HOME=str(self.venv.parent),
                   RUTTLA_BIN_DIR=str(self.home / "bin"), RUTTLA_CHANNEL=channel,
                   PYTHONPATH=str(self.home), PYTHONUTF8="1", PIP_NO_INDEX="1",
                   PIP_DISABLE_PIP_VERSION_CHECK="1")
        if self.powershell:
            if os.name == "posix":
                (self.home / "python").symlink_to(sys.executable)
                env["PATH"] = str(self.home) + os.pathsep + env["PATH"]
            (self.home / "powershell").touch()
            shutil.copyfile(ROOT / "install.ps1", self.home / "install.ps1")
            cmd, stdin = ["pwsh", "-NoProfile", "-NonInteractive", "-Command", PS_RUN], None
        else:
            # Feed the actual script on stdin, as in curl | sh.
            cmd, stdin = ["sh"], (ROOT / "install.sh").read_bytes()
        result = subprocess.run(cmd, input=stdin, env=env, cwd=self.home,
                                capture_output=True, timeout=60)
        self.output = (result.stdout + result.stderr).decode("utf-8", "replace")
        events = self.home / "events"
        self.events = events.read_text(encoding="utf-8").splitlines() if events.exists() else []
        self.packages = [e for e in self.events if e.startswith("pip ") and e != "pip pip"]
        return result.returncode

    def assert_installed(self, channel, commit):
        package = "pip " + package_requirement(commit)
        self.assertEqual(self.packages, [package, package], self.events)
        base = "GET " + CHANNEL_BASES[channel]
        self.assertLess(self.events.index(base + CHECKSUMS), self.events.index(package))
        self.assertLess(self.events.index(base + MANIFEST), self.events.index(package))
        self.assertIn("update --channel " + channel, self.events)
        self.assertIn(base + ASSET, self.events)
        self.assertEqual(self.installed.read_bytes(), self.engine)
        self.assertIn("engine --version", self.events)
        if not self.powershell:
            self.assertTrue((self.home / "bin" / "ruttla").is_file())

    def assert_rejected(self, reason, *, bootstrap=True, channel="auto"):
        self.assertNotEqual(self.install(channel), 0, self.output)
        self.assertIn(reason, self.output)
        self.assertNotIn(CHANNEL_BASES["nightly"], "\n".join(self.events))
        self.assertFalse(self.installed.exists())
        self.assertNotIn("engine --version", self.events)
        self.assertNotIn("unexpected engine call", self.events)
        self.assertFalse((self.home / "bin" / "ruttla").exists())
        if bootstrap:
            self.assertFalse(any(e.startswith("pip ") for e in self.events), self.events)
        else:
            self.assertEqual(self.packages, ["pip " + package_requirement(STABLE)])

    def test_healthy(self):
        self.release()
        self.assertEqual(self.install(), 0, self.output)
        self.assert_installed("stable", STABLE)

    def test_tampered_engine(self):
        self.release()
        (self.stable / ASSET).write_bytes(self.engine + b"tampered")
        self.assert_rejected(ASSET, bootstrap=False)
        self.assertIn("GET " + CHANNEL_BASES["stable"] + ASSET, self.events)

    def test_tampered_manifest(self):
        self.release()
        (self.stable / MANIFEST).write_bytes(json.dumps({"commit": NIGHTLY}).encode())
        self.assert_rejected("SHA256SUMS")

    def test_missing_manifest_sum(self):
        self.release(omit=MANIFEST)
        self.assert_rejected("SHA256SUMS")

    def test_missing_engine_sum(self):
        self.release(omit=ASSET)
        self.assert_rejected("SHA256SUMS", bootstrap=False)
        self.assertNotIn("GET " + CHANNEL_BASES["stable"] + ASSET, self.events)

    def test_invalid_commit_with_valid_checksum(self):
        self.release(commit="g" * 40)
        self.assert_rejected("Commit")

    def test_malformed_json_with_valid_checksum(self):
        self.release(raw=b"{")
        self.assert_rejected(MANIFEST)

    def test_missing_sums_but_existing_manifest(self):
        (self.stable / MANIFEST).write_bytes(b"{}")
        self.assert_rejected("SHA256SUMS")

    def test_missing_manifest_after_sums(self):
        (self.stable / CHECKSUMS).touch()
        self.assert_rejected(MANIFEST)

    def test_404_switches_to_nightly_and_reports_it(self):
        self.assertEqual(self.install(), 0, self.output)
        self.assertIn("HTTP 404", self.output)
        self.assertIn("nightly", self.output)
        self.assert_installed("nightly", NIGHTLY)

    def test_explicit_stable_never_switches(self):
        self.assert_rejected("404", channel="stable")

    def test_explicit_nightly_skips_stable(self):
        self.release()
        self.assertEqual(self.install("nightly"), 0, self.output)
        self.assertNotIn(CHANNEL_BASES["stable"], "\n".join(self.events))
        self.assert_installed("nightly", NIGHTLY)

    def test_500_never_switches(self):
        (self.stable / "500").touch()
        self.assert_rejected("500")

    def test_network_error_never_switches(self):
        (self.stable / "offline").touch()
        self.assert_rejected("offline")


@unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "POSIX sh required")
class ShellInstallerTests(InstallerCases, unittest.TestCase):
    powershell = False


@unittest.skipUnless(shutil.which("pwsh"), "pwsh not installed")
class PowerShellInstallerTests(InstallerCases, unittest.TestCase):
    powershell = True
