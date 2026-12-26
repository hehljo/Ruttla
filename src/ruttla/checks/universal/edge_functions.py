"""Universal: Supabase Edge Functions ohne Gateway-Prüfung.

Python statt Regel-Datei: die Prüfung verbindet zwei Dateien (config.toml und den
Quelltext der Funktion) — das kann ein Muster über eine Datei nicht.
"""

from __future__ import annotations

import posixpath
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
    strip_comments,
    unmeasured,
)

CHECK_ID = "supabase.verify_jwt_off_without_signature_check"
TITLE = "Edge Function ohne verify_jwt prüft keine Signatur"

ABSCHNITT = re.compile(r"^\[functions\.([A-Za-z0-9_-]+)\]\s*$")
AUS = re.compile(r"^\s*verify_jwt\s*=\s*false\b")
# Eigene Echtheitsprüfung in der Funktion: Apple-JWS, JWT/OIDC über JWKS, Webhook-HMAC.
PRUEFUNG = re.compile(
    r"SignedDataVerifier|verifyAndDecode|jwtVerify\s*\(|createRemoteJWKSet\s*\(|"
    r"crypto\.subtle\.verify\s*\(|timingSafeEqual\s*\(|constructEvent(?:Async)?\s*\(|"
    r"verifySignature\s*\(|verifyWebhook\w*\s*\(|"
    # Benutzer-JWT gegen den Auth-Server (Supabase): belegt am 23.10.2026 (Warteheld
    # google-calendar-connect) — Start prüft das JWT selbst, der Callback läuft per
    # Einmal-State; ohne diese Form war das ein falsch-positiver ERROR.
    r"\.auth\.getUser\s*\(|\.auth\.getClaims\s*\("
)
# Selbst nachgerechneter HMAC ist die zweite gängige Bauform (alle drei Stripe-Webhooks der
# Stichprobe vom 26.12.2026). `sign` allein signiert auch Ausgehendes. Deshalb zählt es nur, wenn die
# Signatur aus dem Kopf der Anfrage bei der rechnenden Funktion oder in einem Vergleich ankommt.
HMAC_NACHGERECHNET = re.compile(r"crypto\.subtle\.sign\s*\(\s*[\"']HMAC[\"']|createHmac\s*\(")
SIGNATURKOPF = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*[\w.]*\bheaders\.get\s*\(\s*[\"'][\w-]*signature[\w-]*[\"']", re.IGNORECASE)

# Lokale Importe (Adapter → `_shared/...`). Verfolgt werden nur die importierten
# NAMEN bis zu ihrer Deklaration — ein Prüfaufruf in einem fremden Export desselben
# Moduls zählt nicht. Linear statt eines Musters mit Klausel-Quantor: erst jedes
# `from "./…"` suchen, dann rückwärts in einem begrenzten Fenster bis zum letzten
# Trenner (; oder Anführungszeichen) das Schlüsselwort. Ein Muster
# `import\s+…*?from` war über langem Leerraum quadratisch (18 s bei 200 KB).
VON = re.compile(r"\bfrom[ \t\r\n]*([\"'])(\.\.?/[^\"'\n]{1,300})\1")
SCHLUESSEL = re.compile(r"\b(import|export)\b")
FENSTER = 3000


def _anweisungen(modul: str):
    """(Schlüsselwort, nur Typ?, Klausel, Pfad) je lokaler import/export-from-Anweisung."""
    for m in VON.finditer(modul):
        anfang = max(0, m.start() - FENSTER)
        trenner = max(modul.rfind(z, anfang, m.start()) for z in ";\"'`")
        fenster = modul[max(anfang, trenner + 1): m.start()]
        kopf = None
        for k in SCHLUESSEL.finditer(fenster):
            kopf = k
        if kopf is None:
            continue
        rest = fenster[kopf.end():].strip()
        nur_typ = rest.startswith("type ") or rest.startswith("type{")
        if nur_typ:
            rest = rest[4:].strip()
        yield kopf.group(1), nur_typ, rest, m.group(2)
DEKL = re.compile(r"^(?:export[ \t]+)?(?:default[ \t]+)?(?:async[ \t]+)?(?:function\*?|const|let|var|class)[ \t]+([A-Za-z_$][\w$]*)", re.M)
OBEN = re.compile(r"^(?:export|function|async|const|let|var|class)\b", re.M)


def _namen(klausel: str) -> list[tuple[str, str]]:
    """Import-/Export-Klausel → (Originalname, lokaler Name); Typ-Spezifizierer fallen weg."""
    paare: list[tuple[str, str]] = []
    rest = klausel
    if "{" in klausel:
        vorne, _, innen = klausel.partition("{")
        innen = innen.partition("}")[0]
        rest = vorne
        for teil in innen.split(","):
            teil = teil.strip()
            if not teil or teil.startswith("type "):
                continue
            orig, _, lokal = teil.partition(" as ")
            paare.append((orig.strip(), (lokal or orig).strip()))
    for teil in rest.split(","):
        teil = teil.strip()
        if teil.startswith("* as "):
            paare.append(("*", teil[5:].strip()))
        elif re.fullmatch(r"[A-Za-z_$][\w$]*", teil):
            paare.append(("default", teil))
    return paare


BEZEICHNER = re.compile(r"(?<![\w$.])[A-Za-z_$][\w$]*")


def _modul(sf) -> dict:
    """Einmal je Datei: Text ohne Kommentare, Anweisungen, Top-Level-Deklarationen."""
    text = strip_comments(sf.text, sf.ext)
    dekl: dict[str, str] = {}
    for m in DEKL.finditer(text):
        ende = OBEN.search(text, m.end())
        stueck = text[m.start(): ende.start() if ende else len(text)]
        dekl.setdefault(m.group(1), stueck)
        if m.group(0).startswith("export default"):
            dekl.setdefault("default", stueck)
    return {"text": text, "anw": list(_anweisungen(text)), "dekl": dekl}


def _ziel(rel: str, spez: str) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(rel), spez))


# Alle Wiederholungen sind begrenzt, auch der Einzug in der Vorschau.
ZUWEISUNG = re.compile(
    r"\b(?:const|let|var)[ \t]{1,20}([A-Za-z_$][\w$]*)[^=;\n]{0,80}=(?!=)([^;]{0,600}?)"
    r"(?:;|\n(?=[ \t]{0,200}(?:const|let|var|if|for|return|await|\}))|\Z)")


def _ohne_texte(text: str) -> str:
    """Gleich langer Text ohne Zeichenketteninhalt; Ausdrücke in `${…}` bleiben Code."""
    aus = list(text)
    offen: list[str] = []  # Anführungszeichen und die Klammern dazwischen
    pos = 0
    while pos < len(text):
        zeichen = text[pos]
        if offen and offen[-1] in "\"'`":
            if zeichen == "\\":
                aus[pos:pos + 2] = "  "[: len(text) - pos]
                pos += 2
                continue
            if zeichen == offen[-1]:
                offen.pop()
            elif offen[-1] == "`" and text.startswith("${", pos):
                offen.append("{")
                pos += 2
                continue
            elif zeichen == "\n" and offen[-1] != "`":
                offen.pop()  # Nicht geschlossen: die Zeile beendet den Text.
            elif zeichen != "\n":
                aus[pos] = " "
        elif zeichen in "\"'`":
            offen.append(zeichen)
        elif offen and zeichen == "{":
            offen.append("{")
        elif offen and zeichen == "}":
            offen.pop()
        pos += 1
    return "".join(aus)


def _argumente(code: str, auf: int) -> list[set[str]]:
    """Bezeichner je Argument des Aufrufs, dessen Klammer bei ``auf`` steht. Ohne schließende
    Klammer in Reichweite leer, also kein Nachweis."""
    tiefe, beginn, teile = 0, auf + 1, []
    for pos in range(auf, min(len(code), auf + 600)):
        zeichen = code[pos]
        if zeichen in "([{":
            tiefe += 1
        elif zeichen in ")]}":
            tiefe -= 1
            if tiefe == 0:
                return [set(BEZEICHNER.findall(teil)) for teil in [*teile, code[beginn:pos]]]
        elif zeichen == "," and tiefe == 1:
            teile.append(code[beginn:pos])
            beginn = pos + 1
    return []


def _aus_hmac(text: str, code: str, koepfe: list[str]) -> set[str]:
    """Variablen, deren Wert aus der HMAC-Berechnung stammt, auch über Zwischenschritte. Ein aus der
    Anfrage gelesener Kopf gehört nie dazu."""
    namen: set[str] = set()
    folgt: dict[str, set[str]] = {}
    for m in ZUWEISUNG.finditer(code):
        ziel = m.group(1)
        if ziel in koepfe or re.search(r"\bheaders\b", m.group(2)):
            continue
        if HMAC_NACHGERECHNET.search(text, m.start(2), m.end(2)):
            namen.add(ziel)
        for quelle in set(BEZEICHNER.findall(m.group(2))):
            folgt.setdefault(quelle, set()).add(ziel)
    offen = list(namen)
    while offen:
        for ziel in folgt.get(offen.pop(), set()) - namen:
            namen.add(ziel)
            offen.append(ziel)
    return namen


def _signatur_kommt_an(start: str, name: str, koepfe: list[str]) -> bool:
    """Geht die gelesene Signatur in die rechnende Funktion ``name`` (oder, wenn im Einstieg selbst
    gerechnet wird, in einen Vergleich)? Lesen und protokollieren genügt nicht."""
    if not koepfe:
        return False
    code = _ohne_texte(start)
    if name != "*":
        return any(set(koepfe) & argument for m in re.finditer(r"(?<![\w$.])" + re.escape(name) + r"[ \t]{0,20}\(", code)
                   if not re.search(r"\bfunction\s{1,20}\*?$", code[max(0, m.start() - 30): m.start()])
                   for argument in _argumente(code, m.end() - 1))
    # Fail closed: Die Gegenseite muss aus dem HMAC stammen. Ein Vergleich mit null, void 0, einem
    # Literal oder einer fremden Konstante prüft die Echtheit nicht.
    berechnet = _aus_hmac(start, code, koepfe)
    for m in re.finditer(r"(?<![\w$.])([A-Za-z_$][\w$]*)[ \t]{0,20}[!=]==?[ \t]{0,20}([A-Za-z_$][\w$]*)(?![\w$]|[ \t]{0,20}[.(\[])", code):
        links, rechts = m.groups()
        if (links in koepfe and rechts in berechnet) or (rechts in koepfe and links in berechnet):
            return True
    for m in re.finditer(r"\b\w{0,60}?[eE]qual\w{0,60}[ \t]{0,20}\(", code):
        argumente = _argumente(code, m.end() - 1)
        for i, argument in enumerate(argumente):
            if argument & set(koepfe) and any(
                    andere & berechnet for j, andere in enumerate(argumente) if j != i):
                return True
    return False


def _geprueft(einstieg, alle: dict) -> bool:
    """Erreicht der Einstieg über benutzte Namen einen Prüfaufruf?"""
    module: dict[str, dict] = {}
    gesehen: set[tuple[str, str]] = set()
    start = _modul(alle[einstieg.rel])["text"] if einstieg.rel in alle else ""
    koepfe = [m.group(1) for m in SIGNATURKOPF.finditer(start)]
    offen = [(einstieg.rel, "*")]
    while offen:
        rel, name = offen.pop()
        if (rel, name) in gesehen or rel not in alle:
            continue
        gesehen.add((rel, name))
        if rel not in module:
            module[rel] = _modul(alle[rel])
        mod = module[rel]
        stueck = mod["text"] if name == "*" else mod["dekl"].get(name)
        if stueck is None:
            for wort, nur_typ, klausel, spez in mod["anw"]:
                if wort == "export" and not nur_typ and klausel.startswith("{"):
                    offen.extend((_ziel(rel, spez), orig) for orig, lokal in _namen(klausel) if lokal == name)
            continue
        if PRUEFUNG.search(stueck) or (
                HMAC_NACHGERECHNET.search(stueck) and _signatur_kommt_an(start, name, koepfe)):
            return True
        benutzt = set(BEZEICHNER.findall(stueck))
        for wort, nur_typ, klausel, spez in mod["anw"]:
            if wort == "import" and not nur_typ:
                offen.extend((_ziel(rel, spez), orig) for orig, lokal in _namen(klausel) if lokal in benutzt)
        offen.extend((rel, n) for n in benutzt & mod["dekl"].keys() if n != name)
    return False


_GUT_CONFIG = "[functions.apple-webhook]\nverify_jwt = false\n"
_GUT_FN = ("import { SignedDataVerifier } from 'npm:@apple/app-store-server-library';\n"
           "const v = new SignedDataVerifier(roots, true, env, bundleId);\n"
           "const n = await v.verifyAndDecodeNotification(body.signedPayload);\n")


@register(
    CHECK_ID,
    TITLE,
    severity=Severity.ERROR,
    guideline="~/.claude/guides/supabase-deploy.md § Edge Function als Webhook fremder Dienste",
    self_tests=[
        SelfTestCase(
            name="verify_jwt aus, Funktion prüft den Absender nicht",
            files={"supabase/config.toml": "[functions.play-rtdn]\nverify_jwt = false\n",
                   "supabase/functions/play-rtdn/index.ts":
                       "Deno.serve(async (req) => { const msg = await req.json(); return new Response('ok'); });\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="verify_jwt aus, Funktion prüft die Apple-Signatur",
            files={"supabase/config.toml": _GUT_CONFIG,
                   "supabase/functions/apple-webhook/index.ts": _GUT_FN},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Prüfaufruf nur im Kommentar zählt nicht",
            files={"supabase/config.toml": _GUT_CONFIG,
                   "supabase/functions/apple-webhook/index.ts":
                       "// TODO: SignedDataVerifier einbauen\nDeno.serve(() => new Response('ok'));\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Funktion ohne Quelltext ist ein Befund, kein Grün",
            files={"supabase/config.toml": "[functions.fehlt]\nverify_jwt = false\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Prüfung im importierten Shared-Handler zählt (belegt Warteheld seven-dlr)",
            files={"supabase/config.toml": "[functions.seven-dlr]\nverify_jwt = false\n",
                   "supabase/functions/seven-dlr/index.ts":
                       "import { handle } from \"../_shared/handler.ts\";\nDeno.serve((r) => handle(r));\n",
                   "supabase/functions/_shared/handler.ts":
                       "import {\n  verifySig,\n} from \"./sig.ts\";\n"
                       "export const handle = (r) => verifySig(r) ? ok() : deny();\n",
                   "supabase/functions/_shared/sig.ts":
                       "import { timingSafeEqual } from \"node:crypto\";\n"
                       "export const verifySig = (r) => timingSafeEqual(a(r), b(r));\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Importierter Shared-Handler ohne Prüfung bleibt ein Befund",
            files={"supabase/config.toml": "[functions.seven-dlr]\nverify_jwt = false\n",
                   "supabase/functions/seven-dlr/index.ts":
                       "import { handle } from \"../_shared/handler.ts\";\nDeno.serve((r) => handle(r));\n",
                   "supabase/functions/_shared/handler.ts":
                       "export const handle = async (r) => apply(await r.json());\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Reiner Typ-Import aus dem Prüfmodul zählt nicht",
            files={"supabase/config.toml": "[functions.seven-dlr]\nverify_jwt = false\n",
                   "supabase/functions/seven-dlr/index.ts":
                       "import type { Sig } from \"../_shared/sig.ts\";\nDeno.serve(() => new Response('ok'));\n",
                   "supabase/functions/_shared/sig.ts":
                       "export type Sig = string;\nexport const v = (a, b) => timingSafeEqual(a, b);\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Prüfung nur in einem fremden Export des importierten Moduls zählt nicht",
            files={"supabase/config.toml": "[functions.seven-dlr]\nverify_jwt = false\n",
                   "supabase/functions/seven-dlr/index.ts":
                       "import { handle } from \"../_shared/util.ts\";\nDeno.serve((r) => handle(r));\n",
                   "supabase/functions/_shared/util.ts":
                       "export const handle = async (r) => apply(await r.json());\n"
                       "export const verifyOther = (a, b) => timingSafeEqual(a, b);\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Ohne Semikolon, Prüfung im lokalen Helfer des Shared-Moduls",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "import type { Cfg } from \"npm:x\"\nimport { handle } from \"../_shared/h.ts\"\n"
                       "Deno.serve((r) => handle(r))\n",
                   "supabase/functions/_shared/h.ts":
                       "function check(r) {\n  return timingSafeEqual(a(r), b(r))\n}\n"
                       "export function handle(r) {\n  return check(r) ? ok() : deny()\n}\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Benutzer-JWT per auth.getUser im Shared-Handler zählt (belegt Warteheld connect)",
            files={"supabase/config.toml": "[functions.connect]\nverify_jwt = false\n",
                   "supabase/functions/connect/index.ts":
                       "import { handle } from \"../_shared/c.ts\";\nDeno.serve((r) => handle(r));\n",
                   "supabase/functions/_shared/c.ts":
                       "export async function handle(r) {\n"
                       "  const { data } = await db.auth.getUser(token(r));\n  return data ? ok() : deny();\n}\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="getUser ohne Auth-Client ist keine Tokenprüfung",
            files={"supabase/config.toml": "[functions.connect]\nverify_jwt = false\n",
                   "supabase/functions/connect/index.ts":
                       "Deno.serve(async (r) => { const u = await repo.getUser(id(r)); return ok(u); });\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="verify_jwt an braucht keine eigene Prüfung",
            files={"supabase/config.toml": "[functions.intern]\nverify_jwt = true\n",
                   "supabase/functions/intern/index.ts": "Deno.serve(() => new Response('ok'));\n"},
            expect=Status.UNMEASURED,
        ),
        SelfTestCase(
            name="HMAC selbst nachgerechnet und mit dem Signaturkopf verglichen",
            files={"supabase/config.toml": "[functions.stripe-webhook]\nverify_jwt = false\n",
                   "supabase/functions/stripe-webhook/index.ts":
                       "async function pruefe(text, sig, key) {\n"
                       "  const mac = await crypto.subtle.sign('HMAC', key, bytes(text));\n"
                       "  return gleich(hex(mac), sig);\n}\n"
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('stripe-signature');\n"
                       "  if (!(await pruefe(await req.text(), sig, KEY))) return new Response('', { status: 401 });\n"
                       "  return new Response('ok');\n});\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="HMAC nur für Ausgehendes prüft den Absender nicht",
            files={"supabase/config.toml": "[functions.melden]\nverify_jwt = false\n",
                   "supabase/functions/melden/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const mac = await crypto.subtle.sign('HMAC', KEY, bytes(await req.text()));\n"
                       "  await fetch(ZIEL, { headers: { 'x-signature': hex(mac) } });\n"
                       "  return new Response('ok');\n});\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Signaturkopf nur protokolliert, HMAC für Ausgehendes",
            files={"supabase/config.toml": "[functions.melden]\nverify_jwt = false\n",
                   "supabase/functions/melden/index.ts":
                       "async function signiere(text) {\n"
                       "  return hex(await crypto.subtle.sign('HMAC', KEY, bytes(text)));\n}\n"
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  if (sig === null) console.log('ohne', sig);\n"
                       "  await fetch(ZIEL, { headers: { 'x-signature': await signiere(await req.text()) } });\n"
                       "  return new Response('ok');\n});\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Signatur nur auf Vorhandensein geprüft (null links)",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())));\n"
                       "  if (null === sig) return new Response('', { status: 401 });\n"
                       "  return new Response(mac);\n});\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Signatur nur gegen ein leeres Literal geprüft",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())));\n"
                       "  if ('' === sig || sig === undefined) return new Response('', { status: 401 });\n"
                       "  return new Response(mac);\n});\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Berechneter Wert steht links im Vergleich",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())));\n"
                       "  if (mac !== sig) return new Response('', { status: 401 });\n"
                       "  return new Response(mac);\n});\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Signatur gegen void 0 geprüft",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  const roh = await crypto.subtle.sign('HMAC', KEY, bytes(await req.text()));\n"
                       "  const mac = hex(roh);\n"
                       "  if (sig === void 0) return new Response('', { status: 401 });\n"
                       "  return new Response(mac);\n});\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Signatur gegen eine fremde Konstante geprüft",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  const roh = await crypto.subtle.sign('HMAC', KEY, bytes(await req.text()));\n"
                       "  const mac = hex(roh);\n"
                       "  if (sig === LEER || istEqual(sig, LEER)) return new Response('', { status: 401 });\n"
                       "  return new Response(mac);\n});\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Vergleich über einen Zwischenschritt",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const sig = req.headers.get('x-signature');\n"
                       "  const roh = await crypto.subtle.sign('HMAC', KEY, bytes(await req.text()));\n"
                       "  const mac = hex(roh);\n"
                       "  if (!timingEqual(sig, mac)) return new Response('', { status: 401 });\n"
                       "  return new Response(mac);\n});\n"},
            expect=Status.PASS,
        ),
        SelfTestCase(
            name="Berechneter Wert erst hinter dem Vergleich",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const signature = req.headers.get('x-signature')\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())))\n"
                       "  if (istEqual(signature, LEER)) return new Response(mac)\n"
                       "  return new Response(mac)\n})\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Zwei Köpfe der Anfrage miteinander verglichen",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const signature = req.headers.get('x-signature')\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())))\n"
                       "  const zweite = req.headers.get('x-mac')\n  if (zweite !== signature) return new Response('', { status: 401 })\n"
                       "  return new Response(mac)\n})\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Name der Berechnung nur in einem Text",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const signature = req.headers.get('x-signature')\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())))\n"
                       "  const LEER = 'mac'\n  if (LEER !== signature) return new Response('', { status: 401 })\n"
                       "  return new Response(mac)\n})\n"},
            expect=Status.FAIL,
        ),
        SelfTestCase(
            name="Vergleich ohne Semikolon mit Vorlage",
            files={"supabase/config.toml": "[functions.hook]\nverify_jwt = false\n",
                   "supabase/functions/hook/index.ts":
                       "Deno.serve(async (req) => {\n"
                       "  const signature = req.headers.get('x-signature')\n"
                       "  const mac = hex(await crypto.subtle.sign('HMAC', KEY, bytes(await req.text())))\n"
                       "  const soll = `v1=${mac}`\n  if (!timingEqual(bytes(signature), bytes(soll))) return new Response('', { status: 401 })\n"
                       "  return new Response(mac)\n})\n"},
            expect=Status.PASS,
        ),
    ],
)
def check_verify_jwt_off(ctx: Context) -> CheckResult:
    """Belegt am 20.10.2026 (Vylea): `handle-play-rtdn` sollte wie der Apple-Webhook
    ohne verify_jwt laufen, prüfte aber das OIDC-Token des Pub/Sub-Push nicht — jeder
    hätte die Funktion anonym auslösen können. Gezählt wird jede Funktion mit
    verify_jwt = false (der Kandidat), nicht nur die durchgefallenen.
    Belegt am 23.10.2026 (Warteheld): ein dünner Adapter importiert den geteilten
    Handler aus `_shared/`; die Prüfung liegt dort. Lokale Importe werden deshalb
    über die benutzten Namen bis zu ihrer Deklaration verfolgt — Typ-Importe nicht,
    und ein Prüfaufruf in einem anderen Export desselben Moduls zählt nicht."""
    alle = {sf.rel: sf for sf in ctx.files(".ts", ".js", ".mjs", ".toml")}
    findings: list[Finding] = []
    units = 0
    for sf in alle.values():
        if not sf.rel.endswith("config.toml"):
            continue
        basis = sf.rel[: -len("config.toml")]
        name = None
        for idx, zeile in enumerate(sf.lines, start=1):
            kopf = ABSCHNITT.match(zeile)
            if kopf:
                name = kopf.group(1)
                continue
            if zeile.lstrip().startswith("["):
                name = None
            if not (name and AUS.match(zeile)):
                continue
            units += 1
            quellen = [alle[p] for p in (f"{basis}functions/{name}/index.{e}" for e in ("ts", "js", "mjs")) if p in alle]
            geprueft = any(_geprueft(q, alle) for q in quellen)
            if geprueft:
                continue
            grund = ("prüft weder Signatur noch Token des Absenders" if quellen
                     else "Quelltext der Funktion nicht gefunden")
            findings.append(Finding(
                check_id=CHECK_ID,
                severity=Severity.ERROR,
                message=f"Funktion '{name}' läuft ohne verify_jwt und {grund} — anonym auslösbar.",
                file=sf.rel, line=idx, evidence=snippet(zeile.strip()),
                fix="verify_jwt = true lassen, bis die Funktion die Echtheit selbst prüft "
                    "(signierter JWS, OIDC-Token über JWKS, Webhook-HMAC oder Benutzer-JWT per auth.getUser).",
                guideline="~/.claude/guides/supabase-deploy.md § Edge Function als Webhook fremder Dienste",
            ))
    if units == 0:
        return unmeasured(CHECK_ID, TITLE, "Keine Edge Function mit verify_jwt = false gefunden.")
    return result_for(CHECK_ID, TITLE, findings, units)
