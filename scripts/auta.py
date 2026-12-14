#!/usr/bin/env python3
"""Pobiera listę lotnisk i krajów z GetRentacar.com (strony z mapą witryny)
i zapisuje data/auta.json, żeby przycisk „Auto” na stronie prowadził
na istniejącą stronę wynajmu przy lotnisku przylotu.

Wynik: {"a": {"ALC": "spain/alc-alicante-elche-airport", ...}, "c": ["spain", ...]}
"""
import json
import os
import re
import time
import urllib.request

BAZA = "https://getrentacar.com/en-US"
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


def pobierz(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (skadtaniej.pl; link checker)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


POMIN = re.compile(r"sitemap|car-rental|blog|about|faq|terms|privacy|contact|help|login|account|partner|affiliate|search|cars")


def main():
    lotniska = {}
    for strona in range(1, 11):
        url = BAZA + "/sitemap-airports" + ("" if strona == 1 else f"/{strona}")
        try:
            html = pobierz(url)
        except Exception as e:
            print("Lotniska, strona", strona, "–", e)
            break
        nowe = 0
        for kraj, kod, reszta in re.findall(r'href=["\'](?:https?://(?:www\.)?getrentacar\.com)?/en-US/([a-z0-9-]+)/([a-z]{3})-([a-z0-9-]*)/?["\']', html, re.I):
            if POMIN.search(kraj):
                continue
            k = kod.upper()
            kraj, kod, reszta = kraj.lower(), kod.lower(), reszta.lower()
            if k not in lotniska:
                lotniska[k] = f"{kraj}/{kod}-{reszta}"
                nowe += 1
        if not nowe:
            break
        time.sleep(1)

    kraje = set(v.split("/")[0] for v in lotniska.values())
    try:
        html = pobierz(BAZA + "/sitemap-countries")
        for slug in re.findall(r'href=["\'](?:https?://(?:www\.)?getrentacar\.com)?/en-US/([a-z-]+)/?["\']', html, re.I):
            if not POMIN.search(slug):
                kraje.add(slug)
    except Exception as e:
        print("Kraje –", e)

    if len(lotniska) < 50:
        raise SystemExit(f"Za mało lotnisk ({len(lotniska)}) – nie zapisuję.")
    os.makedirs(FOLDER, exist_ok=True)
    with open(os.path.join(FOLDER, "auta.json"), "w", encoding="utf-8") as f:
        json.dump({"a": lotniska, "c": sorted(kraje)}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"GetRentacar: {len(lotniska)} lotnisk, {len(kraje)} krajów.")


if __name__ == "__main__":
    main()
