#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robot SkądTaniej: pobiera najtańsze ceny lotów z Travelpayouts (Aviasales Data API)
dla polskich i przygranicznych miast i zapisuje je do data/prices.json.

Uruchamia go GitHub co kilka godzin (plik .github/workflows/ceny.yml).
Potrzebne zmienne środowiskowe:
  TP_TOKEN  – Twój API token z Travelpayouts (sekret w GitHubie, nigdy w kodzie)
  TP_MARKER – Twój numer partnera (marker) do linków, z prowizją
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timezone

# Miasta wylotu (kody miast IATA). Pierwsza grupa: Polska, druga: lotniska przy granicy.
MIASTA = ["WAW", "KRK", "KTW", "GDN", "WRO", "POZ", "RZE", "SZZ", "LUZ", "BZG", "LCJ", "SZY", "IEG", "RDO",
          "BER", "PRG", "VIE", "VNO", "KUN", "BTS", "OSR"]
MIESIACE = 6
WALUTA = "pln"
API = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
DANE = "https://api.travelpayouts.com/data/en/"

TOKEN = os.environ.get("TP_TOKEN", "").strip()
MARKER = os.environ.get("TP_MARKER", "").strip() or "821332"  # Twój numer partnera (ID) Travelpayouts
WYJSCIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "prices.json")


def pobierz(url, naglowki=None):
    for proba in range(4):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "identity", **(naglowki or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(5 * (proba + 1))
                continue
            if e.code in (401, 403):
                sys.exit("Travelpayouts odrzucił token (błąd %s). Sprawdź sekret TP_TOKEN w ustawieniach GitHuba." % e.code)
            print("Błąd HTTP", e.code, url.split("token=")[0])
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
    """Wszystkie strony wyników (po 1000) dla jednego zapytania."""
    wynik = []
    for strona in range(1, 4):
        p = {**parametry, "currency": WALUTA, "sorting": "price", "unique": "false", "direct": "false",
             "limit": 1000, "page": strona, "market": "pl"}
        dane = pobierz(API + "?" + urllib.parse.urlencode(p), {"X-Access-Token": TOKEN})
        time.sleep(0.25)
        rekordy = (dane or {}).get("data") or []
        wynik += rekordy
        if len(rekordy) < 1000:
            break
    return wynik


def main():
    if not TOKEN:
        sys.exit("Brak TP_TOKEN. Dodaj go w GitHub: Settings → Secrets and variables → Actions → New repository secret.")
    dzis = date.today().isoformat()
    ms = miesiace(MIESIACE)
    ow, rt = {}, {}
    for miasto in MIASTA:
        for i, m in enumerate(ms):
            # w jedną stronę
            for r in zapytaj({"origin": miasto, "departure_at": m, "one_way": "true"}):
                o, d = r.get("origin_airport") or r.get("origin"), r.get("destination_airport") or r.get("destination")
                dep = (r.get("departure_at") or "")[:16]
                if not (o and d and dep) or dep[:10] < dzis or r.get("price") is None:
                    continue
                k = (o, d, dep)
                if k not in ow or r["price"] < ow[k][3]:
                    ow[k] = [o, d, dep, round(r["price"]), r.get("transfers") or 0, r.get("airline") or "", r.get("duration_to") or r.get("duration") or 0]
            # tam i z powrotem (powrót w tym samym lub następnym miesiącu)
            for powrot in ms[i:i + 2]:
                for r in zapytaj({"origin": miasto, "departure_at": m, "return_at": powrot, "one_way": "false"}):
                    o, d = r.get("origin_airport") or r.get("origin"), r.get("destination_airport") or r.get("destination")
                    dep, ret = (r.get("departure_at") or "")[:16], (r.get("return_at") or "")[:16]
                    if not (o and d and dep and ret) or dep[:10] < dzis or r.get("price") is None:
                        continue
                    k = (o, d, dep[:10], ret[:10])
                    if k not in rt or r["price"] < rt[k][4]:
                        rt[k] = [o, d, dep, ret, round(r["price"]), r.get("transfers") or 0, r.get("return_transfers") or 0,
                                 r.get("airline") or "", r.get("duration_to") or 0, r.get("duration_back") or 0]
        print(f"{miasto}: razem {len(ow)} lotów w jedną stronę, {len(rt)} tam i z powrotem", flush=True)

    # nazwy i współrzędne lotnisk/miast, które występują w danych
    kody = {x[0] for x in ow.values()} | {x[1] for x in ow.values()} | {x[0] for x in rt.values()} | {x[1] for x in rt.values()}
    miejsca = {}
    lotniska = pobierz(DANE + "airports.json") or []
    miasta = {c["code"]: c for c in (pobierz(DANE + "cities.json") or [])}
    for a in lotniska:
        if a.get("code") in kody:
            c = miasta.get(a.get("city_code")) or {}
            wsp = a.get("coordinates") or c.get("coordinates") or {}
            miejsca[a["code"]] = [c.get("name") or a.get("name") or a["code"], a.get("country_code") or c.get("country_code") or "",
                                  wsp.get("lat"), wsp.get("lon")]
    for k in kody - set(miejsca):  # kody miast zamiast lotnisk
        c = miasta.get(k) or {}
        wsp = c.get("coordinates") or {}
        miejsca[k] = [c.get("name") or k, c.get("country_code") or "", wsp.get("lat"), wsp.get("lon")]

    if not ow and not rt:
        sys.exit("Nie pobrano żadnych cen – zostawiam poprzednie dane bez zmian.")
    wynik = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "currency": WALUTA.upper(), "marker": MARKER,
        "places": miejsca,
        "ow": sorted(ow.values(), key=lambda x: x[3]),
        "rt": sorted(rt.values(), key=lambda x: x[4]),
    }
    os.makedirs(os.path.dirname(WYJSCIE), exist_ok=True)
    with open(WYJSCIE, "w", encoding="utf-8") as f:
        json.dump(wynik, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Zapisano: {len(ow)} + {len(rt)} cen, {len(miejsca)} miejsc, {os.path.getsize(WYJSCIE)//1024} KB")


if __name__ == "__main__":
    main()
