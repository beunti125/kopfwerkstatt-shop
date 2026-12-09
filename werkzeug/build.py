#!/usr/bin/env python3
"""Baut statische Verkaufsseiten für Digistore24 aus dem Etsy-Export.

Aufruf: python3 build.py <daten-ordner> <ausgabe-ordner>
Platzhalter in config.json: Impressum-Angaben und Digistore24-Kauflinks.
"""
import html, json, re, shutil, sys
from pathlib import Path
from PIL import Image

DATEN = Path(sys.argv[1]); OUT = Path(sys.argv[2])
CFG = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
EXPORT = {str(x["id"]): x for x in json.loads((DATEN / "etsy_export.json").read_text(encoding="utf-8"))}
BILD_MAX = 1400  # Kante in px, Web-Größe
VERBOTEN = ["etsy", "favorit", "spar-tipp", "einzeln kaufst"]  # darf nach Bereinigung nicht mehr vorkommen (außer Zielgruppe „Etsy-Shops“)

ERSETZE = [
    ("Im Paket günstiger, als wenn du alle Vorlagen einzeln kaufst.", "Alle Vorlagen in einem Paket – einmal kaufen, alles dabei."),
    ("Fragen? Schreib mir einfach eine Nachricht.", "Fragen? Schreib mir einfach eine E-Mail."),
    ("Etsy-Shops, Freelancer", "Online-Shops, Freelancer"),
]

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#1f2430;background:#faf8f4;line-height:1.6}
header,footer{background:#1f2430;color:#f4efe6}header a,footer a{color:#f4efe6}
.wrap{max-width:960px;margin:0 auto;padding:16px 20px}header .wrap{display:flex;justify-content:space-between;align-items:center}
.logo{font-weight:700;font-size:1.25rem;text-decoration:none}
h1{font-size:1.9rem;line-height:1.25;margin:.6em 0 .3em}h3{margin:1.6em 0 .4em;font-size:1.1rem;letter-spacing:.02em}
.hero{display:grid;grid-template-columns:1fr 1fr;gap:28px;align-items:start}@media(max-width:760px){.hero{grid-template-columns:1fr}}
.hero img{width:100%;border-radius:10px;box-shadow:0 4px 18px rgba(0,0,0,.12)}
.preis{font-size:2rem;font-weight:700;margin:.2em 0}.klein{font-size:.85rem;color:#5b6170}
.kaufen{display:inline-block;background:#c8402f;color:#fff;padding:14px 28px;border-radius:8px;font-weight:700;text-decoration:none;font-size:1.1rem;margin:10px 0}
.kaufen:hover{background:#a83426}
.galerie{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:24px 0}.galerie img{width:100%;border-radius:8px}
ul{padding-left:1.2em}.karten{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:20px;margin:20px 0}
.karte{background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,.08);text-decoration:none;color:inherit}
.karte img{width:100%;aspect-ratio:1;object-fit:contain;background:#fff}.karte div{padding:12px 14px}
footer{margin-top:40px;font-size:.9rem}
"""


def seite(titel, inhalt, beschreibung=""):
    f = CFG["impressum"]
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titel)} – Kopfwerkstatt</title><meta name="description" content="{html.escape(beschreibung)}">
<style>{CSS}</style></head><body>
<header><div class="wrap"><a class="logo" href="index.html">Kopfwerkstatt</a><a href="index.html">Alle Produkte</a></div></header>
<main class="wrap">{inhalt}</main>
<footer><div class="wrap">© 2026 {html.escape(f['name'])} · <a href="impressum.html">Impressum</a> · <a href="datenschutz.html">Datenschutz</a><br>
Bestellung und Zahlung über Digistore24 GmbH als Wiederverkäufer.</div></footer></body></html>"""


def beschreibung_html(text):
    text = html.unescape(text)
    for alt, neu in ERSETZE:
        text = text.replace(alt, neu)
    out, liste = [], None
    def zu():
        nonlocal liste
        if liste is not None:
            out.append(f"<{liste}>" + "".join(teile) + f"</{liste}>"); liste = None
    teile = []
    for zeile in text.split("\n"):
        z = zeile.strip()
        if not z:
            zu(); teile = []; continue
        m_bullet = re.match(r"^[✓✔•·\-]\s*(.*)", z)
        m_num = re.match(r"^\d+\.\s+(.*)", z)
        if z.startswith("★") or (z.upper() == z and len(z) < 70 and re.search(r"[A-ZÄÖÜ]{3}", z) and not (m_bullet or m_num)):
            zu(); teile = []; out.append(f"<h3>{html.escape(z.lstrip('★ ').strip())}</h3>"); continue
        if m_bullet or m_num:
            art = "ul" if m_bullet else "ol"
            if liste != art:
                zu(); teile = []; liste = art
            teile.append(f"<li>{html.escape((m_bullet or m_num).group(1))}</li>"); continue
        zu(); teile = []
        out.append(f"<p>{html.escape(z)}</p>")
    zu()
    return "\n".join(out)


def bilder(slug, ziel):
    quelle = DATEN / "bilder" / slug
    namen = []
    for p in sorted(quelle.glob("*.jpg")):
        im = Image.open(p).convert("RGB"); im.thumbnail((BILD_MAX, BILD_MAX))
        n = f"{slug}-{p.stem}.jpg"; im.save(ziel / n, quality=85, optimize=True); namen.append(n)
    assert namen, f"keine Bilder für {slug}"
    return namen


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "img").mkdir(parents=True)
    karten = []
    for p in CFG["produkte"]:
        e = EXPORT[p["etsy_id"]]
        imgs = bilder(p["slug"], OUT / "img")
        desc = beschreibung_html(e["description"])
        low = desc.lower()
        for wort in VERBOTEN:
            assert wort not in low, f"{p['slug']}: '{wort}' noch im Text"
        link = p.get("kauflink") or "#KAUFLINK-FEHLT"
        knopf = f'<a class="kaufen" href="{html.escape(link)}">Jetzt kaufen &amp; sofort herunterladen</a>'
        inhalt = f"""
<div class="hero"><img src="img/{imgs[0]}" alt="{html.escape(p['titel'])}">
<div><h1>{html.escape(p['titel'])}</h1><p>{html.escape(p['kurz'])}</p>
<div class="preis">{p['preis']}</div><div class="klein">inkl. MwSt. · digitales Produkt, kein Versand</div>
{knopf}<div class="klein">Sichere Bezahlung über Digistore24 (PayPal, Karte, SEPA u. a.). Download direkt nach dem Kauf.</div></div></div>
<div class="galerie">{''.join(f'<img src="img/{n}" alt="" loading="lazy">' for n in imgs[1:])}</div>
{desc}
<p>{knopf}</p>"""
        (OUT / f"{p['slug']}.html").write_text(seite(p["titel"], inhalt, p["kurz"]), encoding="utf-8")
        karten.append(f'<a class="karte" href="{p["slug"]}.html"><img src="img/{imgs[0]}" alt=""><div><b>{html.escape(p["titel"])}</b><br>{p["preis"]}</div></a>')
    idx = f"<h1>Kopfwerkstatt – Vorlagen und Spiele zum Sofort-Download</h1><p>Durchdachte Excel-Vorlagen für Geld und Ordnung und Rätselspiele zum Ausdrucken. Komplett auf Deutsch.</p><div class='karten'>{''.join(karten)}</div>"
    (OUT / "index.html").write_text(seite("Vorlagen und Spiele", idx, "Excel-Vorlagen und Rätselspiele zum Sofort-Download"), encoding="utf-8")
    f = CFG["impressum"]
    imp = f"""<h1>Impressum</h1><p>Angaben gemäß § 5 DDG</p><p>{html.escape(f['name'])}<br>{html.escape(f['strasse'])}<br>{html.escape(f['ort'])}</p>
<p>Telefon: {html.escape(f['telefon'])}<br>E-Mail: {html.escape(f['email'])}</p><p>Verantwortlich für den Inhalt: {html.escape(f['name'])}, Anschrift wie oben.</p>
<p>Die Produkte werden über Digistore24 GmbH als Wiederverkäufer verkauft. Vertragspartner beim Kauf ist Digistore24.</p>
<p>Plattform der EU zur Online-Streitbeilegung: Wir sind nicht bereit und nicht verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen.</p>"""
    (OUT / "impressum.html").write_text(seite("Impressum", imp), encoding="utf-8")
    ds = f"""<h1>Datenschutzerklärung</h1><h3>Verantwortlicher</h3><p>{html.escape(f['name'])}, {html.escape(f['strasse'])}, {html.escape(f['ort'])}, {html.escape(f['email'])}</p>
<h3>Hosting</h3><p>Diese Seiten werden bei {html.escape(CFG['hoster'])} gehostet. Beim Aufruf verarbeitet der Hoster technisch notwendige Daten (z. B. IP-Adresse, Zeitpunkt, aufgerufene Seite) in Server-Logfiles. Rechtsgrundlage: Art. 6 Abs. 1 lit. f DSGVO.</p>
<h3>Keine Cookies, kein Tracking</h3><p>Diese Seiten setzen keine Cookies und verwenden keine Analyse- oder Werbedienste.</p>
<h3>Bestellung</h3><p>Beim Klick auf „Jetzt kaufen“ wechseln Sie zu Digistore24 GmbH. Dort gelten deren Datenschutzhinweise. Für die Abwicklung erhalten wir von Digistore24 die zur Bestellung nötigen Daten.</p>
<h3>Ihre Rechte</h3><p>Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung, Datenübertragbarkeit und Widerspruch sowie auf Beschwerde bei einer Datenschutz-Aufsichtsbehörde.</p>"""
    (OUT / "datenschutz.html").write_text(seite("Datenschutz", ds), encoding="utf-8")
    # Prüfungen
    for h in OUT.glob("*.html"):
        t = h.read_text(encoding="utf-8")
        for src in re.findall(r'src="(img/[^"]+)"', t):
            assert (OUT / src).exists(), f"{h.name}: Bild fehlt {src}"
    offen = [p["slug"] for p in CFG["produkte"] if not p.get("kauflink")]
    platz = "PLATZHALTER" in json.dumps(CFG["impressum"])
    print("fertig:", len(CFG["produkte"]), "Produktseiten", "| Kauflinks offen:", offen, "| Impressum offen:", platz)


main()
