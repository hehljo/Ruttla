# Ruttla installieren (Windows): eigene Python-Umgebung, dann Paket und
# passende Rust-Engine aus dem letzten GitHub-Release (`ruttla update`).
#
#   irm https://raw.githubusercontent.com/hehljo/Ruttla/main/install.ps1 | iex
#
# Erneut ausfuehren oder `ruttla update` holt den neuesten Stand.
# Einstellbar: RUTTLA_HOME (Vorgabe %LOCALAPPDATA%\ruttla),
# RUTTLA_CHANNEL (auto|stable|nightly).
# Bewusst nur ASCII: Windows PowerShell 5.1 liest Dateien ohne BOM als ANSI.

$ErrorActionPreference = 'Stop'

$RuttlaHome = if ($env:RUTTLA_HOME) { $env:RUTTLA_HOME } else { Join-Path $env:LOCALAPPDATA 'ruttla' }
$Channel = if ($env:RUTTLA_CHANNEL) { $env:RUTTLA_CHANNEL } else { 'auto' }

function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "ruttla-install: '$Exe $($Arguments -join ' ')' endete mit Exit $LASTEXITCODE." }
}

# Python >= 3.11: zuerst der Launcher `py -3`, dann `python`.
$Python = $null
foreach ($cand in @(@('py', '-3'), @('python'))) {
    if (-not (Get-Command $cand[0] -ErrorAction SilentlyContinue)) { continue }
    $candArgs = @($cand | Select-Object -Skip 1)
    & $cand[0] @candArgs -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>$null
    if ($LASTEXITCODE -eq 0) { $Python = $cand; break }
}
if (-not $Python) { throw 'ruttla-install: Python >= 3.11 nicht gefunden (https://www.python.org/downloads/ oder winget install Python.Python.3.13).' }
$PyArgs = @($Python | Select-Object -Skip 1)

$Venv = Join-Path $RuttlaHome 'venv'
Invoke-Checked $Python[0] ($PyArgs + @('-m', 'venv', $Venv))
$VenvPython = Join-Path $Venv 'Scripts\python.exe'
$Ruttla = Join-Path $Venv 'Scripts\ruttla.exe'
# Identischer Python-Block in install.sh, damit beide Skripte einzeln laufen.
$ResolveRelease = @'
import hashlib
import http.client
import json
import re
import sys
import urllib.error
import urllib.request

repo = 'https://github.com/hehljo/Ruttla'
bases = {'stable': repo + '/releases/latest/download/',
         'nightly': repo + '/releases/download/nightly/'}
manifest = 'ruttla-release.json'

def fetch(channel, name):
    try:
        with urllib.request.urlopen(bases[channel] + name, timeout=60) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise

def resolve(requested):
    channel = 'stable' if requested == 'auto' else requested
    if channel not in bases:
        raise ValueError('RUTTLA_CHANNEL muss auto, stable oder nightly sein')
    sums = fetch(channel, 'SHA256SUMS')
    if sums is None and requested == 'auto' and fetch(channel, manifest) is None:
        print('Kein stable-Release (HTTP 404), verwende nightly.', file=sys.stderr)
        channel = 'nightly'
        sums = fetch(channel, 'SHA256SUMS')
    if sums is None:
        raise ValueError(f'{channel}: SHA256SUMS fehlt (HTTP 404)')
    raw = fetch(channel, manifest)
    if raw is None:
        raise ValueError(f'{channel}: {manifest} fehlt (HTTP 404)')
    hashes = [parts[0].lower() for line in sums.decode().splitlines()
              if len(parts := line.split()) == 2 and parts[1] in (manifest, '*' + manifest)]
    if hashes != [hashlib.sha256(raw).hexdigest()]:
        raise ValueError(f'{manifest}: SHA256SUMS-Eintrag fehlt, ist doppelt oder falsch')
    try:
        info = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f'{manifest}: ungueltiges JSON') from exc
    if not isinstance(info, dict) or info.get('channel', channel) != channel:
        raise ValueError(f'{manifest}: ungueltiges Manifest fuer {channel}')
    commit = info.get('commit')
    if not isinstance(commit, str) or not re.fullmatch('[0-9a-fA-F]{40}', commit):
        raise ValueError(f'{manifest}: ungueltiger Commit (40 Hex-Zeichen erwartet)')
    return channel, f'{repo}/archive/{commit}.tar.gz'

try:
    print(*resolve(sys.argv[1]))
except (OSError, http.client.HTTPException, ValueError) as exc:
    sys.exit(f'ruttla-install: Release nicht lesbar: {exc}')
'@
$Release = Invoke-Checked $VenvPython @('-c', $ResolveRelease, $Channel)
$Channel, $Archive = $Release -split ' ', 2
$Bootstrap = "ruttla @ $Archive"
Invoke-Checked $VenvPython @('-m', 'pip', 'install', '--quiet', '--upgrade', 'pip')
Invoke-Checked $VenvPython @('-m', 'pip', 'install', '--quiet', $Bootstrap)
# Ueber python -m statt ruttla.exe: pip ersetzt sonst die laufende ruttla.exe,
# und Windows sperrt sie (WinError 32, belegt im Release-Lauf vom 2026-10-05).
Invoke-Checked $VenvPython @('-m', 'ruttla', 'update', '--channel', $Channel)

$Scripts = Join-Path $Venv 'Scripts'
$UserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (-not (($UserPath -split ';') -contains $Scripts)) {
    $NewPath = if ($UserPath) { "$UserPath;$Scripts" } else { $Scripts }
    [Environment]::SetEnvironmentVariable('Path', $NewPath, 'User')
    Write-Host "Hinweis: $Scripts wurde zum Benutzer-PATH hinzugefuegt - neues Terminal oeffnen."
}
$env:Path = "$Scripts;$env:Path"
Write-Host "Ruttla installiert: $Ruttla ($(& $Ruttla --version))"
