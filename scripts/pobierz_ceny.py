#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robot SkądTaniej: pobiera najtańsze ceny lotów z Travelpayouts (Aviasales Data API)
z miast w całej Europie i zapisuje je do data/<KRAJ>.json + data/index.json.

Uruchamia go GitHub co kilka godzin (plik .github/workflows/ceny.yml).
Zmienne środowiskowe:
  TP_TOKEN  – API token z Travelpayouts (sekret w GitHubie, nigdy w kodzie)
  TP_MARKER – numer partnera (opcjonalnie, domyślnie poniżej)
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timezone

# Miasta wylotu (kody miast IATA) według krajów. Dopisz/usuń, ile chcesz.
KRAJE = {
    "PL": "WAW KRK KTW GDN WRO POZ RZE SZZ LUZ BZG LCJ SZY IEG RDO",
    "DE": "BER FRA MUC HAM DUS CGN STR HAJ NUE LEJ BRE DTM FMM NRN HHN DRS",
    "GB": "LON MAN EDI BHX BRS GLA LPL NCL EMA LBA ABZ BFS",
    "IE": "DUB ORK SNN NOC",
    "FR": "PAR NCE LYS MRS TLS BOD NTE MPL BIQ EAP",
    "ES": "MAD BCN AGP ALC PMI VLC SVQ BIO TCI LPA ACE FUE IBZ GRO REU SCQ MAH",
    "PT": "LIS OPO FAO FNC PDL",
    "IT": "ROM MIL VCE NAP BLQ PSA FLR CTA PMO BRI CAG TRN OLB BDS VRN",
    "NL": "AMS EIN RTM", "BE": "BRU CRL", "LU": "LUX", "CH": "ZRH GVA",
    "AT": "VIE SZG INN GRZ", "CZ": "PRG BRQ OSR", "SK": "BTS KSC", "HU": "BUD DEB",
    "LT": "VNO KUN PLQ", "LV": "RIX", "EE": "TLL",
    "DK": "CPH BLL AAL", "SE": "STO GOT MMX", "NO": "OSL BGO TRD SVG TOS TRF", "FI": "HEL RVN", "IS": "REK",
    "GR": "ATH SKG HER CHQ RHO CFU JTR JMK KGS ZTH", "CY": "LCA PFO", "MT": "MLA",
    "HR": "ZAG SPU DBV ZAD PUY", "SI": "LJU", "RS": "BEG INI", "BA": "SJJ TZL", "ME": "TGD TIV",
    "AL": "TIA", "MK": "SKP OHD", "XK": "PRN", "BG": "SOF VAR BOJ", "RO": "BUH CLJ IAS TSR SBZ", "MD": "KIV",
    "TR": "IST AYT ADB DLM BJV ESB",
}
# Lotniska za granicą pokazywane także w pliku danego kraju (np. Berlin dla Polski)
DODATKOWE = {"PL": "BER PRG VIE VNO KUN BTS OSR"}

MIESIACE = 6
WALUTA = "pln"
API = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
LATEST = "https://api.travelpayouts.com/aviasales/v3/get_latest_prices"  # podaje, kiedy cenę znaleziono (found_at)
MAX_WIEK_H = 48  # pokazuj tylko ceny znalezione w ciągu ostatnich 48 godzin
DANE = "https://api.travelpayouts.com/data/en/"
TOKEN = os.environ.get("TP_TOKEN", "").strip()
MARKER = os.environ.get("TP_MARKER", "").strip() or "821332"  # Twój numer partnera (ID) Travelpayouts
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


def pobierz(url, naglowki=None):
    for proba in range(5):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "identity", **(naglowki or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(20)
                continue
            if e.code in (500, 502, 503, 504):
                time.sleep(5 * (proba + 1))
                continue
            if e.code in (401, 403):
                sys.exit("Travelpayouts odrzucił token (błąd %s). Sprawdź sekret TP_TOKEN w ustawieniach GitHuba." % e.code)
            print("Błąd HTTP", e.code, url.split("?")[0])
            return None
        except Exception as e:
            print("Błąd sieci:", e)
            time.sleep(5)
    return None


def miesiace(n):
    r, m = date.today().year, date.today().month
    out = []
    for _ in range(n):
        out.append(f"{r}-{m:02d}")
        m += 1
        if m > 12:
            r, m = r + 1, 1
    return out


def zapytaj(parametry):
    wynik = []
    for strona in range(1, 4):
        p = {**parametry, "currency": WALUTA, "sorting": "price", "unique": "false", "direct": "false",
             "limit": 1000, "page": strona, "market": "pl"}
        dane = pobierz(API + "?" + urllib.parse.urlencode(p), {"X-Access-Token": TOKEN})
        time.sleep(0.15)  # limit API: 600 zapytań/min
        rekordy = (dane or {}).get("data") or []
        wynik += rekordy
        if len(rekordy) < 1000:
            break
    return wynik


def czas(s):
    """found_at -> datetime UTC (brak strefy = UTC)."""
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def swiezosc(miasto, ms):
    """Mapa (miasto_z, miasto_do, data_wylotu, data_powrotu) -> (kiedy znaleziono, cena)."""
    mapa = {}
    for m in ms:
        for jedna in ("true", "false"):
            for strona in range(1, 4):
                p = {"origin": miasto, "beginning_of_period": f"{m}-01", "period_type": "month", "one_way": jedna,
                     "currency": WALUTA, "sorting": "price", "show_to_affiliates": "false", "limit": 1000,
                     "page": strona, "market": "pl"}
                dane = pobierz(LATEST + "?" + urllib.parse.urlencode(p), {"X-Access-Token": TOKEN})
                time.sleep(0.15)
                rekordy = (dane or {}).get("data") or []
                for r in rekordy:
                    kiedy = czas(r.get("found_at"))
                    if not kiedy or r.get("value") is None:
                        continue
                    k = (r.get("origin"), r.get("destination"), str(r.get("depart_date") or "")[:10],
                         str(r.get("return_date") or "")[:10] if jedna == "false" else "")
                    if k not in mapa or kiedy > mapa[k][0]:
                        mapa[k] = (kiedy, r["value"])
                if len(rekordy) < 1000:
                    break
    return mapa


def znalezione(r, mapa, cena, powrot=""):
    """Kiedy znaleziono tę cenę (ISO, UTC) albo "" gdy nie wiadomo / cena nieaktualna."""
    k = (r.get("origin"), r.get("destination"), (r.get("departure_at") or "")[:10], powrot)
    x = mapa.get(k)
    if not x:
        return ""
    kiedy, wartosc = x
    if cena < 0.9 * wartosc:   # świeża najniższa cena jest wyraźnie wyższa -> nasza tania już nieaktualna
        return ""
    return kiedy.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def link_oferty(r):
    """Parametry konkretnej oferty z pola "link" (np. /search/WAW1512BCN2012 1?t=...), bez ścieżki."""
    link = r.get("link") or ""
    if "?" not in link:
        return ""
    q = urllib.parse.parse_qsl(link.split("?", 1)[1])
    zostaw = [(k, v) for k, v in q if k == "t"]  # tylko identyfikator oferty, żeby pliki były lekkie
    return urllib.parse.urlencode(zostaw)


def zbierz_miasto(miasto, ms, dzis, ow, rt):
    mapa = swiezosc(miasto, ms)
    for i, m in enumerate(ms):
        for r in zapytaj({"origin": miasto, "departure_at": m, "one_way": "true"}):
            o, d = r.get("origin_airport") or r.get("origin"), r.get("destination_airport") or r.get("destination")
            dep = (r.get("departure_at") or "")[:16]
            if not (o and d and dep) or dep[:10] < dzis or r.get("price") is None:
                continue
            k = (o, d, dep)
            if k not in ow or r["price"] < ow[k][3]:
                ow[k] = [o, d, dep, round(r["price"]), r.get("transfers") or 0, r.get("airline") or "", r.get("duration_to") or r.get("duration") or 0, link_oferty(r), znalezione(r, mapa, r["price"])]
        for powrot in ms[i:i + 2]:
            for r in zapytaj({"origin": miasto, "departure_at": m, "return_at": powrot, "one_way": "false"}):
                o, d = r.get("origin_airport") or r.get("origin"), r.get("destination_airport") or r.get("destination")
                dep, ret = (r.get("departure_at") or "")[:16], (r.get("return_at") or "")[:16]
                if not (o and d and dep and ret) or dep[:10] < dzis or r.get("price") is None:
                    continue
                k = (o, d, dep[:10], ret[:10])
                if k not in rt or r["price"] < rt[k][4]:
                    rt[k] = [o, d, dep, ret, round(r["price"]), r.get("transfers") or 0, r.get("return_transfers") or 0,
                             r.get("airline") or "", r.get("duration_to") or 0, r.get("duration_back") or 0, link_oferty(r), znalezione(r, mapa, r["price"], ret[:10])]


def main():
    if not TOKEN:
        sys.exit("Brak TP_TOKEN. Dodaj go w GitHub: Settings → Secrets and variables → Actions → New repository secret.")
    dzis = date.today().isoformat()
    ms = miesiace(MIESIACE)
    start = time.time()

    # 1) ceny z każdego miasta (każde miasto tylko raz)
    miasta = []
    for lista in list(KRAJE.values()) + list(DODATKOWE.values()):
        for m in lista.split():
            if m not in miasta:
                miasta.append(m)
    ow, rt = {}, {}
    for n, miasto in enumerate(miasta, 1):
        zbierz_miasto(miasto, ms, dzis, ow, rt)
        print(f"[{n}/{len(miasta)}] {miasto}: razem {len(ow)} + {len(rt)} cen, {int(time.time() - start)} s", flush=True)
    if not ow and not rt:
        sys.exit("Nie pobrano żadnych cen – zostawiam poprzednie dane bez zmian.")

    # 1b) tylko świeże ceny (znalezione w ostatnich MAX_WIEK_H godzinach)
    teraz_dt = datetime.now(timezone.utc)

    def swieze(found):
        k = czas(found) if found else None
        return bool(k) and (teraz_dt - k).total_seconds() <= MAX_WIEK_H * 3600
    n_ow = sum(1 for x in ow.values() if swieze(x[8]))
    n_rt = sum(1 for x in rt.values() if swieze(x[11]))
    udzial = (n_ow + n_rt) / max(1, len(ow) + len(rt))
    print(f"Świeże ceny (do {MAX_WIEK_H} h): {n_ow} z {len(ow)} w jedną stronę, {n_rt} z {len(rt)} tam i z powrotem ({udzial:.0%})")
    if udzial >= 0.03:
        ow = {k: x for k, x in ow.items() if swieze(x[8])}
        rt = {k: x for k, x in rt.items() if swieze(x[11])}
        filtr = True
    else:
        print("UWAGA: za mało cen z datą znalezienia – nie filtruję (zostawiam wszystkie ceny).")
        filtr = False

    # 2) nazwy, kraje i współrzędne lotnisk/miast
    kody = {x[0] for x in ow.values()} | {x[1] for x in ow.values()} | {x[0] for x in rt.values()} | {x[1] for x in rt.values()}
    lotniska = {a["code"]: a for a in (pobierz(DANE + "airports.json") or []) if a.get("code")}
    miasta_info = {c["code"]: c for c in (pobierz(DANE + "cities.json") or []) if c.get("code")}
    miejsca = {}
    for k in kody:
        a = lotniska.get(k) or {}
        c = miasta_info.get(a.get("city_code") or k) or {}
        wsp = a.get("coordinates") or c.get("coordinates") or {}
        miejsca[k] = [c.get("name") or a.get("name") or k, a.get("country_code") or c.get("country_code") or "",
                      wsp.get("lat"), wsp.get("lon")]
    # do którego miasta należy lotnisko wylotu (np. BGY -> MIL)
    miasto_lotniska = {x[0]: (lotniska.get(x[0]) or {}).get("city_code") or x[0] for x in list(ow.values()) + list(rt.values())}

    # 3) podział na pliki krajów
    os.makedirs(FOLDER, exist_ok=True)
    teraz = datetime.now(timezone.utc).isoformat(timespec="minutes")
    indeks = {"updated": teraz, "marker": MARKER, "currency": WALUTA.upper(), "countries": {}}
    for kraj in KRAJE:
        dodatkowe = set(DODATKOWE.get(kraj, "").split())

        def nasze(lot):
            return (miejsca.get(lot) or ["", ""])[1] == kraj or miasto_lotniska.get(lot) in dodatkowe or lot in dodatkowe
        o_list = sorted((x for x in ow.values() if nasze(x[0])), key=lambda x: x[3])
        r_list = sorted((x for x in rt.values() if nasze(x[0])), key=lambda x: x[4])
        if not o_list and not r_list:
            continue
        # loty powrotne w jedną stronę (z dowolnego miejsca do naszego kraju) – do łączenia w podróż tam i z powrotem
        cele = {x[1] for x in o_list}
        i_list = sorted((x for x in ow.values() if nasze(x[1]) and not nasze(x[0]) and x[0] in cele), key=lambda x: x[3])
        uzyte = {x[0] for x in o_list + r_list} | {x[1] for x in o_list + r_list}
        plik = {"updated": teraz, "currency": WALUTA.upper(), "marker": MARKER, "country": kraj,
                "places": {k: miejsca[k] for k in uzyte if k in miejsca}, "ow": o_list, "rt": r_list, "in": i_list,
                "max_age_h": MAX_WIEK_H if filtr else 0}
        with open(os.path.join(FOLDER, f"{kraj}.json"), "w", encoding="utf-8") as f:
            json.dump(plik, f, ensure_ascii=False, separators=(",", ":"))
        wyloty = {x[0] for x in o_list + r_list if (miejsca.get(x[0]) or ["", ""])[1] == kraj}
        indeks["countries"][kraj] = {"airports": len(wyloty), "fares": len(o_list) + len(r_list)}
        print(f"{kraj}: {len(o_list)} + {len(r_list)} cen")
    with open(os.path.join(FOLDER, "index.json"), "w", encoding="utf-8") as f:
        json.dump(indeks, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Gotowe: {len(indeks['countries'])} krajów w {int(time.time() - start)} s")


if __name__ == "__main__":
    main()
