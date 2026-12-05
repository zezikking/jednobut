#!/usr/bin/env python3
"""Jednobut – generator strony z aktualnymi ogłoszeniami z OLX.

Użycie:
    python3 build.py            # pobiera oferty z OLX (wymaga olx_user_id w config.json)
    python3 build.py --sample   # buduje stronę z przykładowych danych (offers.sample.json)

Wynik trafia do katalogu public/ (gotowy do wrzucenia na dowolny hosting).
Tylko biblioteka standardowa Pythona – nic nie trzeba instalować.
"""
import datetime as dt
import html
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "public"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SITE = CFG.get("site_url", "").rstrip("/")
API = "https://www.olx.pl/api/v1/offers/?offset={off}&limit=50&user_id={uid}"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
CACHE = ROOT / "offers.json"  # ostatnio pobrana lista ofert (zapas, gdy OLX nie odpowie)


# ---------------------------------------------------------------- dane z OLX
def _get(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "application/json, text/plain, */*",
        "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8", "Referer": "https://www.olx.pl/"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _guess(title):
    t = title.lower()
    side = "lewy" if re.search(r"\blew[ya]", t) else "prawy" if re.search(r"\bpraw[ya]", t) else ""
    m = re.search(r"(?:rozm(?:iar)?\.?|r\.|nr\.?|eu)\s*(\d{2}(?:[.,]5)?)", t) or re.search(r"\b(3\d|4\d)(?:[.,]5)?\b", t)
    return side, (m.group(1).replace(",", ".") if m else "")


def _convert(o):
    price, pval = "", None
    for p in o.get("params", []):
        if p.get("key") == "price":
            v = p.get("value") or {}
            price, pval = v.get("label", ""), v.get("value")
    img = ""
    if o.get("photos"):
        img = o["photos"][0]["link"].replace("{width}", "400").replace("{height}", "400")
    side, size = _guess(o.get("title", ""))
    return {
        "title": o.get("title", "").strip(),
        "price": price, "price_value": pval,
        "url": o.get("url"), "image": img,
        "city": ((o.get("location") or {}).get("city") or {}).get("name", ""),
        "side": side, "size": size,
        "created": o.get("created_time", ""),
    }


def fetch_offers(uid):
    offers, off = [], 0
    while True:
        data = _get(API.format(off=off, uid=uid)).get("data", [])
        offers += [_convert(o) for o in data]
        if len(data) < 50:
            break
        off += 50
    return offers


RAW = ROOT / "olx.json"  # odpowiedź API OLX zapisana ręcznie z przeglądarki (Ctrl+S)


def load_raw():
    """Czyta olx.json, olx2.json, ... zapisane z przeglądarki (po 50 ofert na plik)."""
    offers, seen = [], set()
    for f in sorted(ROOT.glob("olx*.json")):
        txt = html.unescape(f.read_text(encoding="utf-8-sig", errors="replace"))
        txt = txt[txt.index("{"):txt.rindex("}") + 1]
        for o in json.loads(txt).get("data", []):
            if o.get("url") not in seen:
                seen.add(o.get("url"))
                offers.append(_convert(o))
    return offers


# ---------------------------------------------------------------- HTML
SHOE_SVG = (ROOT / "static" / "favicon.svg").read_text(encoding="utf-8").strip()
e = lambda s: html.escape(str(s or ""), quote=True)


def card(o):
    img = (f'<img src="{e(o["image"])}" alt="{e(o["title"])}" loading="lazy" width="400" height="400">'
           if o.get("image") else f'<div class="noimg" aria-hidden="true">{SHOE_SVG}</div>')
    tags = "".join(f'<span class="tag">{e(t)}</span>' for t in [
        o.get("side") and f'{o["side"]} but', o.get("size") and f'rozm. {o["size"]}', o.get("city")] if t)
    return f'''<li class="card">
  <a href="{e(o["url"])}" target="_blank" rel="noopener" title="Zobacz ogłoszenie na OLX: {e(o["title"])}">
    {img}
    <div class="body">
      <h3>{e(o["title"])}</h3>
      <div class="tags">{tags}</div>
      <div class="row"><strong class="price">{e(o["price"])}</strong><span class="cta">Zobacz na OLX →</span></div>
    </div>
  </a>
</li>'''


def jsonld(offers):
    items = []
    for i, o in enumerate(offers, 1):
        prod = {"@type": "Product", "name": o["title"], "url": o["url"]}
        if o.get("image"):
            prod["image"] = o["image"]
        if o.get("price_value") is not None:
            prod["offers"] = {"@type": "Offer", "price": o["price_value"], "priceCurrency": "PLN",
                              "availability": "https://schema.org/InStock", "url": o["url"],
                              "itemCondition": "https://schema.org/UsedCondition"}
        items.append({"@type": "ListItem", "position": i, "item": prod})
    graph = [
        {"@type": "WebSite", "name": "Jednobut", "url": SITE + "/", "inLanguage": "pl-PL"},
        {"@type": "ItemList", "name": "Pojedyncze buty na sprzedaż", "numberOfItems": len(offers), "itemListElement": items},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]},
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)


FAQ = [
    ("Czym jest jednobut?",
     "Jednobut to pojedynczy but – sam lewy albo sam prawy – sprzedawany bez pary. Przydaje się osobom po amputacji, "
     "z urazem lub opatrunkiem na jednej nodze, z różnym rozmiarem stóp albo gdy zgubił się jeden but z pary."),
    ("Jak kupić pojedynczy but?",
     "Kliknij wybraną ofertę – przeniesiesz się do ogłoszenia na OLX, gdzie możesz zadać pytanie sprzedawcy, "
     "kupić z przesyłką OLX lub umówić odbiór."),
    ("Czy oferty są aktualne?",
     "Lista jest automatycznie odświeżana na podstawie aktywnych ogłoszeń na OLX kilka razy dziennie."),
]


def render(offers, updated):
    n = len(offers)
    title = "Jednobut – pojedyncze buty (lewy lub prawy) na sprzedaż"
    desc = (f"Jednobut: {n} ofert pojedynczych butów – sam lewy lub sam prawy but w różnych rozmiarach. "
            "Dla osób po amputacji, z urazem nogi lub różnym rozmiarem stóp. Kup taniej na OLX.")
    cards = "\n".join(card(o) for o in offers) or '<li class="empty">Chwilowo brak ofert – zajrzyj wkrótce!</li>'
    profile = CFG.get("olx_profile_url")
    profile_link = f'<a class="btn" href="{e(profile)}" target="_blank" rel="noopener">Wszystkie moje ogłoszenia na OLX</a>' if profile else ""
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in FAQ)
    og_img = next((o["image"] for o in offers if o.get("image")), SITE + "/favicon.svg")
    return f'''<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(SITE)}/">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<meta name="theme-color" content="#e4572e">
<meta property="og:type" content="website">
<meta property="og:locale" content="pl_PL">
<meta property="og:site_name" content="Jednobut">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(SITE)}/">
<meta property="og:image" content="{e(og_img)}">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{jsonld(offers)}</script>
<style>
:root{{--acc:#e4572e;--ink:#1f2a44;--mut:#5b6478;--bg:#faf7f2;--card:#fff}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg);line-height:1.5}}
.wrap{{max-width:1100px;margin:0 auto;padding:0 20px}}
header{{padding:28px 0 8px}}
.brand{{display:flex;align-items:center;gap:12px;text-decoration:none;color:inherit}}
.brand svg{{width:48px;height:48px}}
h1{{font-size:2.4rem;margin:0;letter-spacing:-.02em}}
.lead{{color:var(--mut);max-width:680px;margin:12px 0 4px;font-size:1.05rem}}
.meta{{color:var(--mut);font-size:.85rem}}
h2{{margin:36px 0 14px;font-size:1.4rem}}
.grid{{list-style:none;padding:0;margin:0;display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}}
.card a{{display:flex;flex-direction:column;height:100%;background:var(--card);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 1px 3px rgba(0,0,0,.08);transition:transform .15s,box-shadow .15s}}
.card a:hover,.card a:focus-visible{{transform:translateY(-3px);box-shadow:0 8px 22px rgba(0,0,0,.12)}}
.card img,.noimg{{width:100%;aspect-ratio:1;object-fit:cover;background:#f0ebe3;display:block}}
.noimg{{display:grid;place-items:center}}.noimg svg{{width:45%;opacity:.5}}
.body{{padding:12px 14px 14px;display:flex;flex-direction:column;gap:8px;flex:1}}
.card h3{{font-size:1rem;margin:0;font-weight:600}}
.tags{{display:flex;flex-wrap:wrap;gap:6px}}
.tag{{font-size:.75rem;background:#f3eee6;padding:2px 8px;border-radius:99px;color:var(--mut)}}
.row{{margin-top:auto;display:flex;justify-content:space-between;align-items:center}}
.price{{font-size:1.15rem}}.cta{{color:var(--acc);font-size:.85rem;font-weight:600}}
.btn{{display:inline-block;margin-top:22px;background:var(--acc);color:#fff;padding:10px 18px;border-radius:10px;text-decoration:none;font-weight:600}}
details{{background:var(--card);border-radius:10px;padding:12px 16px;margin-bottom:10px}}
summary{{cursor:pointer;font-weight:600}}
footer{{margin:48px 0 24px;color:var(--mut);font-size:.85rem}}
.empty{{color:var(--mut)}}
</style>
</head>
<body>
<header class="wrap">
  <a class="brand" href="./" aria-label="Jednobut – strona główna">{SHOE_SVG}<h1>Jednobut</h1></a>
  <p class="lead">Pojedyncze buty na sprzedaż – <strong>sam lewy albo sam prawy but</strong>, bez pary. Idealne po amputacji, przy urazie lub opatrunku na jednej nodze, przy różnym rozmiarze stóp albo gdy zgubił się jeden but.</p>
  <p class="meta">{n} aktualnych ofert · aktualizacja: {e(updated)}</p>
</header>
<main class="wrap">
  <h2>Aktualne oferty</h2>
  <ul class="grid">
{cards}
  </ul>
  {profile_link}
  <h2>Pytania i odpowiedzi</h2>
  {faq}
</main>
<footer class="wrap">© {dt.date.today().year} Jednobut · Oferty prowadzą do ogłoszeń w serwisie OLX.pl</footer>
</body>
</html>
'''


def main():
    if "--sample" in sys.argv or not CFG.get("olx_user_id"):
        if "--sample" not in sys.argv:
            print("Brak olx_user_id w config.json – używam danych przykładowych.")
        offers = json.loads((ROOT / "offers.sample.json").read_text(encoding="utf-8"))
    else:
        offers = None
        try:
            offers = fetch_offers(CFG["olx_user_id"])
            if not offers and CFG.get("olx_offer_id"):
                # zapasowo: odczytaj ID konta z jednego z własnych ogłoszeń
                uid = _get(f"https://www.olx.pl/api/v1/offers/{CFG['olx_offer_id']}/")["data"]["user"]["id"]
                print(f"ID konta odczytane z ogłoszenia: {uid} (wpisz je do config.json jako olx_user_id)")
                offers = fetch_offers(uid)
        except Exception as ex:
            print("Nie udało się pobrać ofert z OLX:", ex)
            if any(ROOT.glob("olx*.json")):
                try:
                    offers = load_raw()
                    print(f"Wczytano {len(offers)} ofert z pliku olx.json (zapisanego z przeglądarki)")
                except Exception as ex2:
                    print("Nie udało się odczytać olx.json:", ex2)
        if offers:
            CACHE.write_text(json.dumps(offers, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"Zapisano {len(offers)} ofert do offers.json")
        elif CACHE.exists():
            print("Używam ostatnio zapisanej listy z offers.json")
            offers = json.loads(CACHE.read_text(encoding="utf-8"))
        else:
            sys.exit("Brak ofert: OLX nie odpowiedział i nie ma pliku offers.json. "
                     "Uruchom build.py na swoim komputerze i wgraj offers.json do repozytorium.")
    offers.sort(key=lambda o: o.get("created", ""), reverse=True)
    updated = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).strftime("%d.%m.%Y, %H:%M")
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(render(offers, updated), encoding="utf-8")
    shutil.copy(ROOT / "static" / "favicon.svg", OUT / "favicon.svg")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<url><loc>{SITE}/</loc><lastmod>{dt.date.today()}</lastmod><changefreq>daily</changefreq></url></urlset>\n",
        encoding="utf-8")
    print(f"Gotowe: {len(offers)} ofert → {OUT}/index.html")


if __name__ == "__main__":
    main()
