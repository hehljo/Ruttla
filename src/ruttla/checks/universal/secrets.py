"""Universal: credentials never live in source.

Split from the original checks/universal.py; background and
shared helpers in _common.py.
"""

from __future__ import annotations

import base64
import json
import os
import re

from ruttla.core import (
    CheckResult,
    Context,
    Finding,
    register,
    result_for,
    SelfTestCase,
    Severity,
    snippet,
    Status,
)

from ._common import _is_git_ignored, SOURCE_EXTS

# Cloudflare-Web-Analytics: Beacon-URL als String-Wert, und der Site-Token nur unter
# einem eindeutigen Analytics-Namen (nicht irgendein *_TOKEN wie GITHUB_TOKEN).
BEACON_LITERAL = re.compile(r"[\"'`]https://static\.cloudflareinsights\.com/beacon\.min\.js")
ANALYTICS_TOKEN_ZUWEISUNG = re.compile(
    r"(?<![\w])(?:CF_|CLOUDFLARE_)?(?:WEB_)?(?:ANALYTICS|BEACON|SITE)_TOKEN\s*[:=]\s*[\"'][0-9a-f]{32}[\"']",
    re.IGNORECASE)


# ===========================================================================
# Secrets
# ===========================================================================

def _demo_jwt(role: str, iss: str, payload: str | None = None) -> str:
    """Prüf-Token für die Selbsttests, erst zur Laufzeit gebaut — als Literal
    im Quelltext meldet dieser Check seine eigenen Testdaten. `payload`
    setzt die Nutzlast roh (für doppelte Schlüssel)."""
    def enc(text: str) -> str:
        return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")
    body = payload or json.dumps(
        {"iss": iss, "ref": "abcdefghijklmnop", "role": role, "iat": 1700000000})
    return (enc(json.dumps({"alg": "HS256", "typ": "JWT"})) + "." + enc(body)
            + ".c2lnbmF0dXJlLWRlci1rZXk")


# Aussteller der öffentlichen Supabase-Schlüssel: gehostet und lokale CLI.
# Genau diese, kein Präfix — "supabase-irgendwas" ist ein fremder Dienst.
_SUPABASE_ISSUERS = {"supabase", "supabase-demo"}


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        # {"role":"service_role","role":"anon"} liest json.loads als anon,
        # ein anderer Parser als service_role — so ein Token ist nie öffentlich.
        raise ValueError("doppelter Schlüssel in der JWT-Nutzlast")
    return dict(pairs)


# In Test-/Skriptpfaden wird nur herabgestuft, was dort meist ein
# synthetischer Wert ist: generische Zuweisungen und JWTs. Anbieterformate
# (ghp_, sk-ant-, AKIA …), private Schlüssel und service_role bleiben überall
# Fehler — ein echter Token in scripts/ ist genauso im Verlauf.
AUX_HERABSTUFBAR = frozenset({"Zugangsdaten im Klartext", "JWT mit Nutzdaten"})


def _is_public_supabase_key(token: str) -> bool:
    """Öffentlicher Supabase-anon-Key: Rolle anon UND Aussteller Supabase.
    Jeder Fehler beim Lesen heißt: kein anon-Key — also Befund (fail closed)."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload),
                          object_pairs_hook=_no_duplicate_keys)
        return (isinstance(data, dict) and data.get("role") == "anon"
                and data.get("iss") in _SUPABASE_ISSUERS)
    except Exception:  # noqa: BLE001 — auch RecursionError: im Zweifel melden
        return False


def _parser_delimiter_pair(raw: str, following: str, marker: str) -> bool:
    """Two standalone byte constants used as envelope delimiters by Python parsers."""
    def assigns(line: str, value: str) -> bool:
        return bool(re.fullmatch(
            r"""\s*[A-Za-z_]\w*\s*=\s*b(["'])""" + re.escape(value) + r"""\1\s*""",
            line,
        ))

    return assigns(raw, marker) and assigns(following, marker.replace("BEGIN ", "END ", 1))


# Ein Wert aus lauter Wörtern („pruefstand-token", „sk_test_debug_no_server") oder aus Zählreihen
# sieht nicht erzeugt aus: Zufall mischt Ziffern und Buchstaben (8 von 10 Stichproben, 26.12.2026).
# Still fällt er nur in Test-, Skript- und Beispielpfaden weg, wenn er sich selbst als Attrappe
# ausweist. Überall sonst bleibt er als Warnung stehen: Auch ein schwaches Geheimnis kann echt
# sein, und „gate" oder „debug" steht ebenso in ausgelieferten Schlüsseln.
_SEQUENCE = re.compile(r"0123456789(?:abcdef)?|ABCDEFGHIJKLMNOPQRSTUVWXYZ|abcdefghijklmnopqrstuvwxyz")
_WORD = re.compile(r"(?:[a-z]+|[A-Z][a-z]+|[A-Z]+)\d{0,3}")
# Längere Buchstabenfolgen sind eher Base64 als ein Wort; „nachbarschaftshilfe" hat 19.
_LONGEST_WORD = 20
_COUNTING_UUID = re.compile(r"\d{1,2}0{6,7}-0000-\d000-\d000-0{8,11}\d{1,4}")
_DUMMY_WORD = re.compile(
    r"(?i)(?:^|[-_+])(?:test\w*|mock\w*|dummy|debug|probe|fixture|synthetic|invalid|seeded|gate|pr(?:ü|ue)fstand)(?=$|[-_+])")
# Hinter diesen Namen ist eine Wortfolge oft der echte, selbst ausgedachte Wert.
_CHOSEN_BY_HAND = re.compile(r"(?i)passw|secret|signing|jwt|session")


def _word_value(name: str, assignment: str) -> str | None:
    """``"dummy"``: ausgewiesene Attrappe, ``"words"``: nur Wörter, ``None``: wie ein Geheimnis."""
    if _CHOSEN_BY_HAND.search(name):
        return None
    return _word_shape(re.split(r"[\"']", assignment)[1])


def _word_shape(value: str) -> str | None:
    if len(re.split(r"[-_+=/]+", value)) < 2:
        return None  # „QWxhZGRpbjpvcGVu" besteht auch nur aus Buchstaben.
    parts = [p for p in re.split(r"[-_+=/]+", _SEQUENCE.sub("", value)) if p]
    if not all(_WORD.fullmatch(p) and len(p) <= _LONGEST_WORD for p in parts):
        return None
    return "dummy" if _DUMMY_WORD.search(value) else "words"


def _only_searched_for(raw: str, start: int, end: int) -> bool:
    """Ist der PEM-Kopf nur Suchmuster oder Vorlage? Fail closed: Es zählen allein die Formen, in
    denen dahinter kein Schlüssel stehen kann. Alles andere bleibt ein Befund."""
    before, after = raw[:start], raw[end:]
    if re.search(r"[A-Za-z0-9+/]{16,}", after):
        return False
    if re.search(r"/$", before) and re.match(r"/[a-z]*\s*[,)]", after):
        return True  # Regex-Literal
    if re.search(r"(?:replace|includes|startsWith|startswith|indexOf|split|find)\(\s*[rb]?[\"'`]$", before):
        return bool(re.match(r"(?:\\n)?[\"'`]\s*[,)]", after))
    # Vorlage, die den Rumpf aus einer Variablen einsetzt.
    return bool(re.match(r"(?:\\r)?(?:\\n)?\$\{", after))


@register(
    "secrets.hardcoded_credential",
    "Geheimnis oder Schlüssel steht im Quelltext",
    severity_note=('`warning` für generische Zuweisungen und JWTs in Test-, Skript- und Beispielpfaden und für Werte, die nur aus Wörtern bestehen; Anbieterformate bleiben überall `error`.'),
    severity=Severity.ERROR,
    guideline="CLAUDE.md § Supabase / WEB § 5b",
    safe_by_default=True,
    self_tests=[
        SelfTestCase(
            name="GitHub-Token im Code",
            files={"src/a.ts": 'const t = "ghp_' + "a" * 36 + '";\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Supabase-anon-Key ist öffentlich",
            files={"supabase.public.env": "SUPABASE_ANON_KEY=" + _demo_jwt('anon', 'supabase') + "\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="service_role-JWT bleibt ein Befund",
            files={"supabase.public.env": "SUPABASE_KEY=" + _demo_jwt('service_role', 'supabase') + "\n"},
            expect=Status.FAIL,
            expect_finding_contains="JWT",
        ),
        SelfTestCase(
            name="anon-Key verdeckt keinen service_role-Key in derselben Zeile",
            files={"keys.env": "KEYS=" + _demo_jwt('anon', 'supabase') + "," + _demo_jwt('service_role', 'supabase') + "\n"},
            expect=Status.FAIL,
            expect_finding_contains="JWT",
        ),
        SelfTestCase(
            name="Rolle anon eines fremden Ausstellers bleibt ein Befund",
            files={"keys.env": "TOKEN_X=" + _demo_jwt('anon', 'auth.example-dienst.de') + "\n"},
            expect=Status.FAIL,
            expect_finding_contains="JWT",
        ),
        SelfTestCase(
            name="Aussteller mit Supabase-Präfix ist nicht Supabase",
            files={"keys.env": "TOKEN_Y=" + _demo_jwt("anon", "supabase-fremd") + "\n"},
            expect=Status.FAIL,
            expect_finding_contains="JWT",
        ),
        SelfTestCase(
            name="Doppelte Rolle in der Nutzlast ist nie öffentlich",
            files={"keys.env": "TOKEN_Z=" + _demo_jwt("", "", payload=(
                '{"iss":"supabase","role":"service_role","ref":"abcdefghijklmnop",'
                '"role":"anon"}')) + "\n"},
            expect=Status.FAIL,
            expect_finding_contains="JWT",
        ),
        SelfTestCase(
            name="Neuer Supabase-Secret-Key",
            files={"keys.env": "SUPABASE_KEY=sb_" + "secret_" + "Ab3" * 12 + "\n"},
            expect=Status.FAIL,
            expect_finding_contains="Supabase-Secret-Key",
        ),
        SelfTestCase(
            name="Lokaler CLI-anon-Key (supabase-demo) ist öffentlich",
            files={"supabase.public.env": "SUPABASE_ANON_KEY="
                   + _demo_jwt("anon", "supabase-demo") + "\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Cloudflare-Web-Analytics-Site-Token ist öffentlich",
            files={"src/analytics.ts": "export const BEACON_URL = 'https://static.cloudflareinsights.com/beacon.min.js';\n"
                   "export const ANALYTICS_TOKEN = '" + "0123456789abcdef" * 2 + "';\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Beacon-Datei deckt kein anderes Geheimnis",
            files={"src/analytics.ts": "export const BEACON_URL = 'https://static.cloudflareinsights.com/beacon.min.js';\n"
                   "export const API_KEY = '" + "0123456789abcdef" * 2 + "';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Beacon-URL nur im Kommentar schaltet nichts frei",
            files={"src/analytics.ts": "// https://static.cloudflareinsights.com/beacon.min.js\n"
                   "export const ANALYTICS_TOKEN = '" + "0123456789abcdef" * 2 + "';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Anderer *_TOKEN in der Beacon-Datei bleibt ein Befund",
            files={"src/analytics.ts": "export const BEACON_URL = 'https://static.cloudflareinsights.com/beacon.min.js';\n"
                   "export const GITHUB_TOKEN = '" + "0123456789abcdef" * 2 + "';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Geheimnis in derselben Zeile wie der Site-Token bleibt ein Befund",
            files={"src/analytics.ts": "export const BEACON_URL = 'https://static.cloudflareinsights.com/beacon.min.js';\n"
                   "export const ANALYTICS_TOKEN = '" + "0123456789abcdef" * 2 + "'; const password = '" + "S0mmer" + "Sonne2026xyzAB" + "';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Hex-Token ohne Beacon bleibt ein Befund",
            files={"src/a.ts": "export const ANALYTICS_TOKEN = '" + "0123456789abcdef" * 2 + "';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Key aus der Umgebung",
            files={"src/a.ts": 'const t = process.env.GITHUB_TOKEN;\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Python-Parser mit zwei isolierten Envelope-Markern",
            files={"parser.py": 'START = b"-----BEGIN ' + 'OPENSSH PRIVATE KEY-----"\n'
                                'END = b"-----END ' + 'OPENSSH PRIVATE KEY-----"\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Schlüsselblock neben einem gesunden Parser-Markierungspaar",
            files={"parser.py": 'START = b"-----BEGIN ' + 'OPENSSH PRIVATE KEY-----"\n'
                                'END = b"-----END ' + 'OPENSSH PRIVATE KEY-----"\n'
                                'VALUE = b"""-----BEGIN ' + 'OPENSSH PRIVATE KEY-----\n'
                                'c3ludGhldGlj\n-----END OPENSSH PRIVATE KEY-----"""\n'},
            expect=Status.FAIL,
            expect_finding_contains="Privater Schlüssel",
        ),
        SelfTestCase(
            name="Wortfolge ist ein Attrappenwert",
            files={"tests/gate.mjs": "const SESSION = { access_token: 'pruefstand-" + "token', };\n"
                               "login({ apiKey: 'sk_test_debug_" + "no_server' });\n"
                               "const TOKEN = 'testtoken-" + "branding-0123456789" + "abcdef';\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Wortfolge hinter password und JWT_SECRET bleibt ein Befund",
            files={"db.ts": "const password = 'correct-horse-" + "battery-staple';\n"
                            "const JWT_SECRET = 'test-signing-" + "key-value';\n"},
            expect=Status.FAIL,
            expect_findings=2,
        ),
        SelfTestCase(
            name="Wortfolge ohne Attrappenwort bleibt sichtbar",
            files={"api.ts": "const apiKey = 'correct-horse-" + "battery-staple';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Attrappenwort im ausgelieferten Code bleibt sichtbar",
            files={"src/api.ts": "const apiKey = 'gate-keeper-" + "production';\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Attrappenwert verdeckt keinen echten in derselben Zeile",
            files={"keys.ts": "const a = { token: 'pruefstand-" + "token', secret: 'q7Rk2" + "Zp9Lw4Xv8Tn' };\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="PEM-Kopf nur zum Entfernen gesucht",
            files={"jwt.ts": 'const body = pem\n  .replace(/-----BEGIN ' + 'PRIVATE KEY-----/, "")\n'
                             '  .replace(/-----END ' + 'PRIVATE KEY-----/, "")\n  .replace(/\\s+/g, "");\n'
                             'const pem = `-----BEGIN ' + 'PRIVATE KEY-----\\n${body}\\n-----END ' + 'PRIVATE KEY-----`;\n'},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Schlüssel einzeilig mit maskierten Umbrüchen",
            files={"k.json": '{"private_key": "-----BEGIN ' + 'PRIVATE KEY-----\\nMIIEvQIBADANBgkq\\n-----END ' + 'PRIVATE KEY-----"}\n'},
            expect=Status.FAIL,
            expect_finding_contains="Privater Schlüssel",
        ),
        SelfTestCase(
            name="Schlüssel aus verketteten Zeilen",
            files={"k.js": "const k = '-----BEGIN " + "PRIVATE KEY-----\\n' +\n  'MIIEvQIBADANBgkqhkiG9w0B\\n' +\n  '-----END " + "PRIVATE KEY-----';\n"},
            expect=Status.FAIL,
            expect_finding_contains="Privater Schlüssel",
        ),
        SelfTestCase(
            name="Schlüssel mit doppelt maskierten Umbrüchen",
            files={"k.json": '{"key": "-----BEGIN ' + 'PRIVATE KEY-----\\\\r\\\\nMIIEvQIBADANBgkq"}\n'},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Auskommentierter und fortgesetzter Schlüssel",
            files={"a.py": "# -----BEGIN " + "RSA PRIVATE KEY-----\n# MIIEvQIBADANBgkq\n",
                   "b.sh": "K='-----BEGIN " + "PRIVATE KEY-----\\\nMIIEvQIBADANBgkq'\n"},
            expect=Status.FAIL,
            expect_findings=2,
        ),
        SelfTestCase(
            name="replace() mit echtem Schlüssel dahinter",
            files={"c.js": "const k = t.replace('-----BEGIN " + "PRIVATE KEY-----MIIEvQIBADANBgkqhkiG9w0', '');\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Ausgewiesene Attrappen in Tests",
            files={"tests/a.test.ts": "const a = { clientSecret: 'synthetic-" + "secret' };\n"
                                      "const b = { claim_token: '12000000-0000-" + "4000-8000-000000000001' };\n"
                                      "const c = { token: '" + "ab" * 12 + "' };\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Erzeugter Wert im Test bleibt sichtbar, auch mit Attrappenwort oder Nullgruppe",
            files={"tests/a.test.ts": "const a = { clientSecret: 'q7Rk2" + "Zp9Lw4Xv8Tn' };\n"
                                      "const b = { token: 'test-q7Rk2" + "Zp9Lw4Xv8Tn' };\n"
                                      "const c = { token: '7f3a91c2-0000-" + "4b1d-9e6f-2ac8d5071be4' };\n"},
            expect=Status.FAIL,
            expect_findings=3,
        ),
    ],
)
def check_secrets(ctx: Context) -> CheckResult:
    """Erkennt Geheimnisse an ihrer FORM (Präfix, Entropie, Struktur), nicht am
    Variablennamen — ein Name ist eine Existenzprüfung, kein Wert."""
    # Ignore rules must not conceal credentials in local source/config files.
    # Keep the existing .env/example policy below. JWT parsing, cross-line
    # beacon state and per-finding severity need Python, not a pattern rule.
    ctx = ctx.including_gitignored()
    title = "Geheimnis oder Schlüssel steht im Quelltext"
    # Use each fixed prefix both in its pattern and to select patterns once
    # per file. A missing prefix cannot affect any finding in that file.
    signatures = [
        ("ghp_", r"[A-Za-z0-9]{36}", "GitHub Personal Access Token"),
        ("github_pat_", r"[A-Za-z0-9_]{50,}", "GitHub Fine-grained Token"),
        ("sk-", r"(proj-)?[A-Za-z0-9_\-]{32,}", "OpenAI API-Key"),
        ("sk-ant-", r"[A-Za-z0-9_\-]{30,}", "Anthropic API-Key"),
        ("AIza", r"[0-9A-Za-z_\-]{35}", "Google API-Key"),
        ("AKIA", r"[0-9A-Z]{16}", "AWS Access Key ID"),
        ("xox", r"[baprs]-[A-Za-z0-9\-]{10,}", "Slack Token"),
        ("-----BEGIN ", r"(RSA |EC |OPENSSH |PGP |DSA )?PRIVATE KEY-----", "Privater Schlüssel"),
        # Neue Supabase-Schlüssel (seit 2025) sind keine JWTs mehr; der
        # geheime trägt sein Präfix, der öffentliche heißt sb_publishable_.
        ("sb_secret_", r"[A-Za-z0-9_\-]{20,}", "Supabase-Secret-Key"),
        ("eyJ", r"[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}",
         # Fehler, nicht Warnung: ein nicht öffentlicher JWT (service_role,
         # Nutzersitzung) ist ein Geheimnis. Die frühere WARNING wurde nie
         # wirksam, weil die Engine jede Befundschwere mit dem Check-Standard
         # überschrieb; ohne diese Zeile wäre ein service_role-JWT nach dem
         # Engine-Fix nicht mehr blockierend (Korpus 30.10.2026: 13 Funde).
         "JWT mit Nutzdaten"),
    ]
    prefixed = [(prefix, re.compile(re.escape(prefix) + suffix), label)
                for prefix, suffix, label in signatures]
    generic = [
        # Der blosse Rollenname ist ein SQL-Bezeichner und kommt in jedem
        # Grant/Policy vor — ein Signal, das im legitimen Normalfall anschlägt,
        # ist eine Warnung, nie allein ein Befund. Gemeldet wird nur, wo der
        # Name einen WERT zugewiesen bekommt. Belegt an einer realen Web-App:
        # 1042 von 1045 Treffern kamen aus generierten Katalog-Dumps.
        (re.compile(r"(?i)service_role[\w]*\s*[:=]\s*[\"'][A-Za-z0-9._\-]{20,}[\"']"),
         "Supabase service_role-Schlüssel"),
        (re.compile(r"(?i)(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*"
                    r"[\"'][A-Za-z0-9+/=_\-]{16,}[\"']"),
         "Zugangsdaten im Klartext"),
    ]
    # Platzhalter und Beispiele sind keine Geheimnisse.
    placeholder = re.compile(
        r"(?i)(your[_-]?|example|placeholder|dummy|sample|xxx+|\.\.\.|<[^>]+>"
        r"|changeme|redacted|\*{4,}|test[_-]?key|fake|process\.env|import\.meta\.env"
        r"|os\.environ|getenv|System\.getenv|ProcessInfo)"
    )
    env_example = re.compile(r"(?i)(\.env\.example|\.env\.sample|\.env\.template)")

    findings: list[Finding] = []
    units = 0
    scan_exts = (*SOURCE_EXTS, ".json", ".yaml", ".yml", ".toml", ".xml",
                 ".plist", ".env", ".sh", ".properties", ".cfg", ".ini")
    for sf in ctx.all_files():
        base = os.path.basename(sf.rel)
        if sf.ext not in scan_exts and not base.startswith(".env"):
            continue
        if env_example.search(sf.rel):
            continue
        # .env liegt per Konvention in .gitignore und IST der richtige Ort für
        # ein Geheimnis. Gemeldet wird nur, wenn sie nicht ignoriert ist —
        # dann ist sie im Verlauf und das Geheimnis kompromittiert.
        if base.startswith(".env") and _is_git_ignored(ctx, sf.rel):
            continue
        # Testskripte und lokale Werkzeuge sind kein ausgelieferter Code. Der
        # Befund bleibt, wird aber zur Warnung herabgestuft.
        is_aux = bool(re.search(
            r"(?i)(^|/)(test|tests|scripts?|tools?|bench|examples?|fixtures?)(/|$)"
            r"|\.(test|spec)\.", sf.rel))
        units += 1
        # Der Site-Token von Cloudflare Web Analytics steht per Bauform in jeder
        # ausgelieferten Seite (data-cf-beacon / beacon.min.js?token=) — öffentlich wie
        # ein Supabase-anon-Key. Belegt am 20.10.2026 (Vylea, analytics.ts). Ausgenommen
        # nur ein 32-stelliger Hex-Wert unter einem *TOKEN-Namen in einer Datei, die den
        # Beacon lädt; jedes andere Geheimnis dort bleibt rot.
        # Der Beacon zählt nur als String-Wert außerhalb eines Kommentars — sonst
        # schaltete eine Kommentarzeile mit der URL die Prüfung für die Datei ab.
        laedt_beacon = any(BEACON_LITERAL.search(z) and not z.lstrip().startswith(("//", "#", "*", "/*"))
                           for z in sf.lines)
        patterns = [(pat, label) for prefix, pat, label in prefixed if prefix in sf.text] + generic
        for idx, raw in enumerate(sf.lines, start=1):
            for pat, label in patterns:
                m = pat.search(raw)
                if not m:
                    continue
                if placeholder.search(raw):
                    break
                if (label == "Privater Schlüssel" and sf.ext == ".py" and idx < len(sf.lines)
                        and _parser_delimiter_pair(raw, sf.lines[idx], m.group(0))):
                    continue
                if label == "Privater Schlüssel" and all(
                        _only_searched_for(raw, hit.start(), hit.end()) for hit in pat.finditer(raw)):
                    continue
                words_only = False
                if label == "Zugangsdaten im Klartext":
                    kinds = {_word_value(re.search(r"[\w-]*$", raw[:hit.start()]).group(0) + hit.group(1),
                                         hit.group(0)) for hit in pat.finditer(raw)}
                    # In Tests gilt die ausgewiesene Attrappe auch hinter `secret`; dazu
                    # Zähl-UUIDs und Wiederholungen wie „abababab".
                    if is_aux and all(
                            _word_shape(value) == "dummy" or _COUNTING_UUID.fullmatch(value) or len(set(value)) <= 3
                            for value in (re.split(r"[\"']", hit.group(0))[1] for hit in pat.finditer(raw))):
                        continue
                    words_only = None not in kinds
                # Ein Supabase-anon-Key ist öffentlich (Schutz über RLS) und
                # gehört in jeden Client. Belegt am 08.10.2026 (Merkma): die
                # eingecheckten öffentlichen Werte für Xcode-Builds wurden
                # blockierend gemeldet. Entschieden wird an der Rolle im
                # Token, nicht am Dateinamen — ein service_role-JWT bleibt rot.
                if label == "JWT mit Nutzdaten":
                    # Jeder JWT der Zeile zählt, nicht nur der erste: ein
                    # anon-Key davor darf keinen service_role-Key verdecken.
                    offen = [t for t in pat.finditer(raw)
                             if not _is_public_supabase_key(t.group(0))]
                    if not offen:
                        continue
                    m = offen[0]
                # Ausgenommen wird nur die Analytics-Zuweisung selbst: steht in derselben
                # Zeile noch ein Geheimnis, bleibt die Zeile rot (Prüfbereich = Fundstelle).
                am = ANALYTICS_TOKEN_ZUWEISUNG.search(raw) if (
                    label == "Zugangsdaten im Klartext" and laedt_beacon) else None
                if am:
                    rest = raw[:am.start()] + " " * (am.end() - am.start()) + raw[am.end():]
                    m = pat.search(rest)
                    if not m:
                        continue
                # service_role nur melden, wenn es ein Wert ist, kein Kommentar
                # über die Regel oder eine Server-seitige Umgebungsvariable.
                if label.startswith("Supabase") and re.search(
                    r"(?i)(process\.env|import\.meta\.env|os\.environ|Deno\.env|//|#)", raw
                ):
                    continue
                masked = raw.replace(m.group(0), "«…»")
                if label == "Privater Schlüssel" or any(
                        candidate.search(masked) for candidate, _ in patterns):
                    # The first match decides the finding. Further matches must
                    # still be kept out of its evidence. A key pattern only covers
                    # the header: in one-line JSON the body follows on the same line.
                    masked = "«…»"
                findings.append(Finding(
                    check_id="secrets.hardcoded_credential",
                    severity=Severity.WARNING if words_only or (is_aux and label in AUX_HERABSTUFBAR) else Severity.ERROR,
                    message=f"{label} im Quelltext gefunden.",
                    file=sf.rel, line=idx,
                    evidence=snippet(masked),
                    fix="Aus einer Umgebungsvariablen beziehen und als Geheimnis "
                        "markieren, nicht nur setzen. Danach den Schlüssel rotieren "
                        "— was im Verlauf steht, ist kompromittiert.",
                    guideline="CLAUDE.md § Supabase / WEB § 5b",
                ))
                break
    return result_for("secrets.hardcoded_credential", title, findings, units)
