#!/usr/bin/env python3
"""Strony pod Google: „Tanie loty z Katowic”, „Tanie loty do Hiszpanii” itd.

Uruchamiane przy każdej publikacji (po pobraniu cen). Czyta data/PL.json
oraz polskie nazwy lotnisk z index.html, zapisuje gotowe strony HTML do
folderu strony (domyślnie _site) i nową mapę witryny (sitemap.xml).

Użycie:  python3 scripts/strony.py _site
"""
import html
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from urllib.parse import urlencode

TU = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(TU, "..")
DOMENA = "https://skadtaniej.pl"

# lotniska wylotu: kod -> (slug, „z …” w dopełniaczu, mianownik)
SKAD = {
    "WAW": ("warszawy", "Warszawy", "Warszawa"), "WMI": ("warszawy", "Warszawy", "Warszawa"),
    "KRK": ("krakowa", "Krakowa", "Kraków"), "KTW": ("katowic", "Katowic", "Katowice"),
    "GDN": ("gdanska", "Gdańska", "Gdańsk"), "WRO": ("wroclawia", "Wrocławia", "Wrocław"),
    "POZ": ("poznania", "Poznania", "Poznań"), "RZE": ("rzeszowa", "Rzeszowa", "Rzeszów"),
    "SZZ": ("szczecina", "Szczecina", "Szczecin"), "LUZ": ("lublina", "Lublina", "Lublin"),
    "BZG": ("bydgoszczy", "Bydgoszczy", "Bydgoszcz"), "LCJ": ("lodzi", "Łodzi", "Łódź"),
    "SZY": ("olsztyna", "Olsztyna", "Olsztyn"), "IEG": ("zielonej-gory", "Zielonej Góry", "Zielona Góra"),
    "RDO": ("radomia", "Radomia", "Radom"),
}

# kraje docelowe: kod -> (slug, „do …” w dopełniaczu, mianownik)
DOKAD = {
    "ES": ("hiszpanii", "Hiszpanii", "Hiszpania"), "IT": ("wloch", "Włoch", "Włochy"),
    "GR": ("grecji", "Grecji", "Grecja"), "PT": ("portugalii", "Portugalii", "Portugalia"),
    "HR": ("chorwacji", "Chorwacji", "Chorwacja"), "TR": ("turcji", "Turcji", "Turcja"),
    "GB": ("wielkiej-brytanii", "Wielkiej Brytanii", "Wielka Brytania"), "FR": ("francji", "Francji", "Francja"),
    "DE": ("niemiec", "Niemiec", "Niemcy"), "NO": ("norwegii", "Norwegii", "Norwegia"),
    "MT": ("malty", "Malty", "Malta"), "CY": ("cypru", "Cypru", "Cypr"), "EG": ("egiptu", "Egiptu", "Egipt"),
    "MA": ("maroka", "Maroka", "Maroko"), "TN": ("tunezji", "Tunezji", "Tunezja"),
    "AE": ("emiratow-arabskich", "Emiratów Arabskich", "Zjednoczone Emiraty Arabskie"),
    "GE": ("gruzji", "Gruzji", "Gruzja"), "AL": ("albanii", "Albanii", "Albania"),
    "ME": ("czarnogory", "Czarnogóry", "Czarnogóra"), "BG": ("bulgarii", "Bułgarii", "Bułgaria"),
    "NL": ("holandii", "Holandii", "Holandia"), "BE": ("belgii", "Belgii", "Belgia"),
    "IE": ("irlandii", "Irlandii", "Irlandia"), "IS": ("islandii", "Islandii", "Islandia"),
    "DK": ("danii", "Danii", "Dania"), "SE": ("szwecji", "Szwecji", "Szwecja"),
    "FI": ("finlandii", "Finlandii", "Finlandia"), "AT": ("austrii", "Austrii", "Austria"),
    "CH": ("szwajcarii", "Szwajcarii", "Szwajcaria"), "CZ": ("czech", "Czech", "Czechy"),
    "HU": ("wegier", "Węgier", "Węgry"), "IL": ("izraela", "Izraela", "Izrael"),
    "JO": ("jordanii", "Jordanii", "Jordania"), "TH": ("tajlandii", "Tajlandii", "Tajlandia"),
    "US": ("usa", "USA", "USA"), "LV": ("lotwy", "Łotwy", "Łotwa"), "LT": ("litwy", "Litwy", "Litwa"),
    "EE": ("estonii", "Estonii", "Estonia"), "RO": ("rumunii", "Rumunii", "Rumunia"),
    "MK": ("macedonii", "Macedonii Północnej", "Macedonia Północna"), "RS": ("serbii", "Serbii", "Serbia"),
    "SI": ("slowenii", "Słowenii", "Słowenia"), "SK": ("slowacji", "Słowacji", "Słowacja"),
    "AM": ("armenii", "Armenii", "Armenia"), "AZ": ("azerbejdzanu", "Azerbejdżanu", "Azerbejdżan"),
    "LU": ("luksemburga", "Luksemburga", "Luksemburg"), "BA": ("bosni", "Bośni i Hercegowiny", "Bośnia i Hercegowina"),
    "CV": ("wysp-zielonego-przyladka", "Wysp Zielonego Przylądka", "Wyspy Zielonego Przylądka"),
    "MV": ("malediwow", "Malediwów", "Malediwy"), "LK": ("sri-lanki", "Sri Lanki", "Sri Lanka"),
    "JP": ("japonii", "Japonii", "Japonia"), "VN": ("wietnamu", "Wietnamu", "Wietnam"),
    "ID": ("indonezji", "Indonezji", "Indonezja"), "MX": ("meksyku", "Meksyku", "Meksyk"),
    "DO": ("dominikany", "Dominikany", "Dominikana"), "KE": ("kenii", "Kenii", "Kenia"),
    "TZ": ("tanzanii", "Tanzanii", "Tanzania"), "SA": ("arabii-saudyjskiej", "Arabii Saudyjskiej", "Arabia Saudyjska"),
}

MIES = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
MIES_PELNE = ["styczniu", "lutym", "marcu", "kwietniu", "maju", "czerwcu", "lipcu", "sierpniu", "wrześniu",
              "październiku", "listopadzie", "grudniu"]


def noce(n):
    return "noc" if n == 1 else ("noce" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "nocy")


def zl(x):
    return f"{int(round(x)):,}".replace(",", " ") + " zł"


def dzien(d):
    return f"{d.day} {MIES[d.month - 1]}"


def polskie_nazwy():
    """Polskie nazwy lotnisk z listy w index.html (RAW)."""
    try:
        t = open(os.path.join(REPO, "index.html"), encoding="utf-8").read()
        raw = re.search(r"const RAW=`([^`]*)`", t).group(1)
    except Exception:
        return {}
    out = {}
    for s in raw.split(";"):
        p = s.strip().split(",")
        if len(p) >= 3 and p[0]:
            out[p[0]] = p[1]
    return out


def miasto(nazwa):
    """„Rzym Fiumicino” -> „Rzym” itp. (krótsza nazwa do tekstu)."""
    for przyrostek in (" Chopin", " Modlin", " Fiumicino", " Ciampino", " Bergamo", " Malpensa", " Linate",
                       " Stansted", " Luton", " Gatwick", " Heathrow", " Beauvais", " Orly", " CDG", " Płd.",
                       " Płn.", " Torp", " Rygge", " Skavsta", " Arlanda", " Treviso"):
        if nazwa.endswith(przyrostek):
            return nazwa[: -len(przyrostek)]
    return nazwa


def wczytaj():
    with open(os.path.join(REPO, "data", "PL.json"), encoding="utf-8") as f:
        return json.load(f)


def oferty(d, pl):
    """Lista ofert: słowniki z o, d, kraj, data tam/powrót, noce, cena, przesiadki, wiek."""
    dzis = date.today().isoformat()
    places = d.get("places", {})
    teraz = datetime.now(timezone.utc)
    wynik = []

    def nazwa(k):
        return pl.get(k) or (places.get(k) or [k])[0]

    def wiek(fa):
        if not fa:
            return None
        try:
            return (teraz - datetime.fromisoformat(fa.replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception:
            return None

    for x in d.get("rt", []):
        o, de, dep, ret, pr, tr, rtr = x[:7]
        fa = x[11] if len(x) > 11 else ""
        if dep[:10] < dzis or o not in SKAD:
            continue
        w = wiek(fa)
        if w is not None and w > 48:
            continue
        kraj = (places.get(de) or ["", ""])[1]
        a, b = date.fromisoformat(dep[:10]), date.fromisoformat(ret[:10])
        if kraj == "PL" or not 1 <= (b - a).days <= 21:
            continue
        wynik.append({"o": o, "d": de, "kraj": kraj, "a": a, "b": b, "n": (b - a).days, "p": pr,
                      "tr": max(tr, rtr), "on": nazwa(o), "dn": nazwa(de), "wiek": w, "rt": True})
    for x in d.get("ow", []):
        o, de, dep, pr, tr = x[:5]
        fa = x[8] if len(x) > 8 else ""
        if dep[:10] < dzis or o not in SKAD:
            continue
        w = wiek(fa)
        if w is not None and w > 48:
            continue
        kraj = (places.get(de) or ["", ""])[1]
        if kraj == "PL":
            continue
        a = date.fromisoformat(dep[:10])
        wynik.append({"o": o, "d": de, "kraj": kraj, "a": a, "b": None, "n": 0, "p": pr, "tr": tr,
                      "on": nazwa(o), "dn": nazwa(de), "wiek": w, "rt": False})
    return wynik


def link(of):
    q = {"kraj": "PL", "skad": of["o"], "dokad": of["d"], "od": of["a"].isoformat()}
    if of["rt"]:
        q["noce"] = of["n"]
    return DOMENA + "/?" + urlencode(q)


def najtansze(lista, klucz, ile):
    """Najtańsza oferta dla każdej wartości klucza (np. każdego miasta docelowego), posortowane po cenie."""
    best = {}
    for of in lista:
        k = klucz(of)
        if k not in best or of["p"] < best[k]["p"]:
            best[k] = of
    return sorted(best.values(), key=lambda x: x["p"])[:ile]


CSS = """:root{--bg:#f4f7fb;--card:#fff;--ink:#0d1b2e;--mut:#4d5d70;--line:#dde5ef;--sky:#1559d6;--acc:#e8492f}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#0a1320;--card:#111d2c;--ink:#e8eef6;--mut:#9fb0c3;--line:#24364b;--sky:#5b93f5;--acc:#ff6b4f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{background:#0b1f4d;color:#fff;padding:14px 0}.wrap{max-width:860px;margin:0 auto;padding:0 16px}
.logo{color:#fff;text-decoration:none;font-weight:800;font-size:20px;display:inline-flex;gap:8px;align-items:center}.logo svg{width:28px;height:28px}
main{padding:24px 0 48px}h1{font-size:clamp(28px,6vw,40px);line-height:1.15;margin:0 0 10px}h2{font-size:22px;margin:30px 0 10px}
.lead{font-size:17px;color:var(--mut);margin:0 0 18px}.cta{display:inline-block;background:var(--sky);color:#fff;text-decoration:none;font-weight:700;padding:13px 20px;border-radius:12px;margin:4px 0 8px}
.list{display:grid;gap:10px;padding:0;margin:0;list-style:none}
.it{display:flex;gap:12px;align-items:center;justify-content:space-between;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px;text-decoration:none;color:inherit}
.it:hover{border-color:var(--sky)}.it b{font-size:17px}.it small{display:block;color:var(--mut);font-size:14px}
.pr{color:var(--acc);font-weight:800;font-size:20px;white-space:nowrap}.pr small{display:block;color:var(--mut);font-size:12px;font-weight:500;text-align:right}
.od{font-size:.6em;font-weight:600;opacity:.8}.faq p{margin:4px 0 14px}.faq h3{font-size:17px;margin:16px 0 2px}
.chips{display:flex;flex-wrap:wrap;gap:8px}.chips a{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:6px 12px;text-decoration:none;color:var(--ink);font-size:14px}
.note{color:var(--mut);font-size:14px}footer{border-top:1px solid var(--line);padding:20px 0 40px;color:var(--mut);font-size:14px}footer a{color:var(--sky)}"""

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="15" fill="#fff"/>'
        '<path d="M7 18.5l18-7-3.2 8.6-4.6-2.1-3.4 4.4-.6-5.5z" fill="#1559d6"/></svg>')


def strona(sciezka, tytul, opis, h1, tresc, faq):
    e = html.escape
    url = f"{DOMENA}/{sciezka}/"
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    faq_html = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in faq)
    return f"""<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(tytul)}</title>
<meta name="description" content="{e(opis)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/icon-192.png">
<meta name="theme-color" content="#0b1f4d">
<meta property="og:type" content="website"><meta property="og:title" content="{e(tytul)}">
<meta property="og:description" content="{e(opis)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{DOMENA}/og.png"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style>
</head>
<body>
<header><div class="wrap"><a class="logo" href="/">{LOGO}SkądTaniej</a></div></header>
<main><div class="wrap">
<h1>{e(h1)}</h1>
{tresc}
<section class="faq"><h2>Najczęstsze pytania</h2>{faq_html}</section>
</div></main>
<footer><div class="wrap">Ceny orientacyjne, znalezione w ciągu ostatnich 48 godzin; aktualizacja co godzinę. Nie sprzedajemy biletów – płacisz bezpośrednio u przewoźnika lub biura.
<br><a href="/">Wyszukiwarka</a> · <a href="/tanie-loty/">Wszystkie kierunki</a> · <a href="/polityka-prywatnosci.html">Polityka prywatności</a></div></footer>
</body>
</html>
"""


def wiersz(of, pokaz_skad):
    e = html.escape
    trasa = f"{e(miasto(of['on']))} → {e(miasto(of['dn']))}" if pokaz_skad else e(miasto(of["dn"]))
    kraj = DOKAD.get(of["kraj"], ("", "", of["kraj"]))[2]
    if of["rt"]:
        kiedy = f"{dzien(of['a'])} – {dzien(of['b'])}, {of['n']} {noce(of['n'])}"
        typ = "tam i z powrotem"
    else:
        kiedy = dzien(of["a"])
        typ = "w jedną stronę"
    bez = "bezpośredni" if of["tr"] == 0 else ("1 przesiadka" if of["tr"] == 1 else f"{of['tr']} przesiadki")
    return (f'<li><a class="it" href="{e(link(of))}"><span><b>{trasa}</b>'
            f'<small>{e(kraj)} · {kiedy} · {bez}</small></span>'
            f'<span class="pr"><span class="od">od </span>{zl(of["p"])}<small>{typ}</small></span></a></li>')


def miesiac_najtanszy(lista):
    best = {}
    for of in lista:
        m = of["a"].month
        if m not in best or of["p"] < best[m]:
            best[m] = of["p"]
    if not best:
        return None
    m = min(best, key=best.get)
    return MIES_PELNE[m - 1], best[m]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "_site")
    try:
        d = wczytaj()
    except Exception as ex:
        print("Brak data/PL.json – pomijam strony:", ex)
        return
    pl = polskie_nazwy()
    wszystkie = oferty(d, pl)
    rt = [x for x in wszystkie if x["rt"]]
    print(f"Oferty: {len(rt)} tam i z powrotem, {len(wszystkie) - len(rt)} w jedną stronę")
    adresy = []
    linki_z, linki_do = [], []

    # 1) „Tanie loty z …” – po jednej stronie na miasto wylotu
    po_slugu = {}
    for k, (slug, dop, mian) in SKAD.items():
        po_slugu.setdefault(slug, (dop, mian, []))[2].append(k)
    for slug, (dop, mian, kody) in po_slugu.items():
        lista = [x for x in wszystkie if x["o"] in kody]
        baza = [x for x in lista if x["rt"]] or lista
        top = najtansze(baza, lambda x: x["d"], 24)
        if len(top) < 3:
            continue
        sciezka = f"tanie-loty-z-{slug}"
        mies = miesiac_najtanszy(baza)
        top3 = ", ".join(f"{miasto(x['dn'])} (od {zl(x['p'])})" for x in top[:3])
        kraje = najtansze(baza, lambda x: x["kraj"], 8)
        faq = [
            (f"Dokąd najtaniej polecieć z {dop}?", f"Obecnie najtańsze kierunki z {dop} to {top3}. Ceny zmieniają się codziennie – sprawdź aktualne w wyszukiwarce SkądTaniej."),
            (f"Kiedy najtaniej polecieć z {dop}?", f"W naszych danych najniższe ceny z {dop} są w {mies[0]} – od {zl(mies[1])}. Najtaniej bywa zwykle we wtorki i środy oraz poza wakacjami." if mies else "Najtaniej bywa zwykle poza wakacjami i świętami."),
            (f"Czy loty z {dop} mogą być tańsze z innego lotniska?", "Tak. W wyszukiwarce SkądTaniej możesz porównać wszystkie lotniska w Polsce naraz i zobaczyć, z którego najtaniej dolecisz do celu."),
        ]
        tresc = (f'<p class="lead">Najtańsze loty z {e_(dop)} – {len(top)} kierunków, ceny znalezione w ciągu ostatnich 48 godzin. '
                 f'Najtaniej: {e_(top3)}.</p>'
                 f'<a class="cta" href="/">Szukaj lotów z {e_(dop)}</a>'
                 f'<h2>Najtańsze kierunki z {e_(dop)}</h2><ul class="list">{"".join(wiersz(x, len(kody) > 1) for x in top)}</ul>'
                 + (f'<h2>Najtańsze kraje</h2><div class="chips">' + "".join(
                     f'<a href="/tanie-loty-do-{DOKAD[x["kraj"]][0]}/">{e_(DOKAD[x["kraj"]][2])} od {zl(x["p"])}</a>'
                     for x in kraje if x["kraj"] in DOKAD) + "</div>")
                 + '<p class="note">Kliknij lot, żeby zobaczyć szczegóły i aktualną cenę. Ceny orientacyjne – mogą się zmienić.</p>')
        zapisz(out, sciezka, strona(sciezka, f"Tanie loty z {dop} – od {zl(top[0]['p'])} | SkądTaniej",
                                   f"Najtańsze loty z {dop}: {top3}. Ceny aktualizowane co godzinę, porównanie wszystkich kierunków.",
                                   f"Tanie loty z {dop}", tresc, faq))
        adresy.append(sciezka)
        linki_z.append((sciezka, mian, top[0]["p"]))

    # 2) „Tanie loty do …” – po jednej stronie na kraj docelowy
    for kk, (slug, dop, mian) in DOKAD.items():
        lista = [x for x in wszystkie if x["kraj"] == kk]
        baza = [x for x in lista if x["rt"]] or lista
        top = najtansze(baza, lambda x: (x["o"], x["d"]), 24)
        if len(top) < 3:
            continue
        sciezka = f"tanie-loty-do-{slug}"
        mies = miesiac_najtanszy(baza)
        miasta = najtansze(baza, lambda x: x["d"], 6)
        skad = najtansze(baza, lambda x: SKAD[x["o"]][0], 5)
        top3 = ", ".join(f"{miasto(x['on'])} → {miasto(x['dn'])} (od {zl(x['p'])})" for x in top[:3])
        faq = [
            (f"Skąd najtaniej polecieć do {dop}?", "Najtańsze wyloty z Polski do " + dop + ": " + ", ".join(f"z {SKAD[x['o']][1]} od {zl(x['p'])}" for x in skad) + "."),
            (f"Które miasta to najtańsze kierunki do {dop}?", "Najtańsze kierunki: " + ", ".join(f"{miasto(x['dn'])} od {zl(x['p'])}" for x in miasta) + "."),
            (f"Kiedy najtaniej polecieć do {dop}?", f"W naszych danych najniższe ceny do {dop} są w {mies[0]} – od {zl(mies[1])}." if mies else "Najtaniej bywa zwykle poza wakacjami i świętami."),
        ]
        tresc = (f'<p class="lead">Najtańsze loty z Polski do {e_(dop)} – {len(top)} połączeń, ceny znalezione w ciągu ostatnich 48 godzin. '
                 f'Najtaniej: {e_(top3)}.</p>'
                 f'<a class="cta" href="/?{urlencode({"kraj": "PL", "dokad": top[0]["d"]})}">Szukaj lotów do {e_(dop)}</a>'
                 f'<h2>Najtańsze loty do {e_(dop)}</h2><ul class="list">{"".join(wiersz(x, True) for x in top)}</ul>'
                 '<p class="note">Kliknij lot, żeby zobaczyć szczegóły i aktualną cenę. Ceny orientacyjne – mogą się zmienić.</p>')
        zapisz(out, sciezka, strona(sciezka, f"Tanie loty do {dop} z Polski – od {zl(top[0]['p'])} | SkądTaniej",
                                   f"Najtańsze loty z Polski do {dop}: {top3}. Ceny aktualizowane co godzinę.",
                                   f"Tanie loty do {dop}", tresc, faq))
        adresy.append(sciezka)
        linki_do.append((sciezka, mian, top[0]["p"]))

    # 3) strona zbiorcza
    if adresy:
        zb = ('<p class="lead">Wszystkie zestawienia najtańszych lotów z Polski – aktualizowane co godzinę.</p>'
              '<h2>Tanie loty z…</h2><div class="chips">' + "".join(
                  f'<a href="/{s}/">{e_(m)} od {zl(p)}</a>' for s, m, p in sorted(linki_z, key=lambda x: x[2])) + "</div>"
              '<h2>Tanie loty do…</h2><div class="chips">' + "".join(
                  f'<a href="/{s}/">{e_(m)} od {zl(p)}</a>' for s, m, p in sorted(linki_do, key=lambda x: x[2])) + "</div>")
        faq = [("Skąd biorą się ceny?", "Pokazujemy najniższe ceny lotów znalezione w ciągu ostatnich 48 godzin. Dokładną, aktualną cenę zobaczysz po kliknięciu w lot."),
               ("Czy sprzedajecie bilety?", "Nie. SkądTaniej to wyszukiwarka – bilet kupujesz bezpośrednio u linii lotniczej lub w biurze podróży.")]
        zapisz(out, "tanie-loty", strona("tanie-loty", "Tanie loty z Polski – wszystkie kierunki | SkądTaniej",
                                         "Najtańsze loty z polskich lotnisk i do popularnych krajów. Ceny aktualizowane co godzinę.",
                                         "Tanie loty z Polski", zb, faq))
        adresy.insert(0, "tanie-loty")

    # 4) mapa witryny
    dzis = date.today().isoformat()
    urls = [f"{DOMENA}/", f"{DOMENA}/polityka-prywatnosci.html"] + [f"{DOMENA}/{a}/" for a in adresy]
    with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in urls:
            f.write(f"  <url><loc>{u}</loc><lastmod>{dzis}</lastmod><changefreq>daily</changefreq></url>\n")
        f.write("</urlset>\n")
    print(f"Strony pod Google: {len(adresy)} (z: {len(linki_z)}, do: {len(linki_do)})")


def e_(s):
    return html.escape(str(s))


def zapisz(out, sciezka, tresc):
    folder = os.path.join(out, sciezka)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(tresc)


if __name__ == "__main__":
    main()
