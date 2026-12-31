#!/usr/bin/env python3
"""Link- und Domain-Wächter: ruft alle externen Links der gebauten Seiten ab (braucht Internet).

python3 tools/linkcheck.py    Exit 1 nur bei echten Fehlern (404/410, Wunsch-Domain fremd belegt)

OK      erreichbar
MANUELL Seite sperrt Programme oder antwortet nicht – einmal im Browser öffnen, kein 404
KAPUTT  Seite gibt es nicht mehr
"""
import html, json, os, re, socket, sys, time, urllib.error, urllib.request
sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KOPF = {"User-Agent": "NordsternLinkcheck/1.0 (+https://nordstern-ffm.github.io/nordstern-frankfurt/)"}


def einordnen(code):
    """HTTP-Code (0 = keine Antwort) in OK, KAPUTT oder MANUELL übersetzen."""
    if 200 <= code < 400:
        return "OK"
    return "KAPUTT" if code in (404, 410) else "MANUELL"


def abrufen(url, versuche=3):
    code = 0
    for n in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=KOPF), timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            code = e.code
            if code not in (429, 500, 502, 503, 504):
                return code
        except (OSError, ValueError):
            code = 0
        if n + 1 < versuche:
            time.sleep(3 * (n + 1))
    return code


def sammeln(root):
    """{url: [Seiten]} aller externen Links der veröffentlichten Seiten (ohne docs/)."""
    funde = {}
    for wurzel, ordner, dateien in os.walk(root):
        ordner[:] = [o for o in ordner if o not in (".git", "docs")]
        for d in dateien:
            if d.endswith(".html"):
                pfad = os.path.join(wurzel, d)
                with open(pfad, encoding="utf-8") as f:
                    for u in set(re.findall(r'<a\b[^>]*\bhref="(https?://[^"]+)"', f.read())):
                        funde.setdefault(html.unescape(u), []).append(os.path.relpath(pfad, root).replace(os.sep, "/"))
    return funde


def domain_belegt(name):
    try:
        socket.getaddrinfo(name, 443)
        return True
    except OSError:
        return False


def main():
    with open(os.path.join(ROOT, "data/site.json"), encoding="utf-8") as f:
        site = json.load(f)
    gruppen = {"OK": [], "MANUELL": [], "KAPUTT": []}
    for url, seiten in sorted(sammeln(ROOT).items()):
        code = abrufen(url)
        gruppen[einordnen(code)].append(f"{url} ({code or 'keine Antwort'}) auf {', '.join(sorted(seiten)[:3])}")
    if not site["domain_bestaetigt"] and domain_belegt(site["domain"]):
        gruppen["KAPUTT"].append(f"Wunsch-Domain {site['domain']} ist schon in Betrieb, aber nicht als unsere bestätigt")
    zeilen = [f"## Link-Wächter: {len(gruppen['OK'])} OK · {len(gruppen['MANUELL'])} manuell · {len(gruppen['KAPUTT'])} kaputt", ""]
    zeilen += [f"- **{g}** {z}" for g in ("KAPUTT", "MANUELL") for z in gruppen[g]]
    print("\n".join(zeilen))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(zeilen) + "\n")
    return 1 if gruppen["KAPUTT"] else 0


if __name__ == "__main__":
    sys.exit(main())
