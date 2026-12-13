# SkądTaniej – najtańsze loty z całej Europy

Darmowa strona z wyszukiwarką tanich lotów z ok. 175 miast w ponad 35 krajach Europy. Działa na GitHub Pages, a robot co 2 godziny
pobiera nowe ceny z Travelpayouts. Twój komputer może być wyłączony.

## Jednorazowa konfiguracja (ok. 15 minut)

### 1. Travelpayouts (ceny i prowizje)
1. Załóż darmowe konto na https://www.travelpayouts.com
2. Przy rejestracji podaj adres swojej strony. Na razie może to być `https://TWOJA-NAZWA.github.io/skadtaniej/`.
3. W panelu znajdź:
   - **API token**: Profil → „API token”. To jest sekret, nikomu go nie pokazuj.
   - **Marker**: Twój numer partnera (liczba, np. 123456). Dzięki niemu dostajesz prowizję.
4. Na liście programów dołącz do **Aviasales**. Dodatkowo możesz złożyć wniosek o **Kiwi.com**.

### 2. Ustawienia projektu na GitHubie
W tym repozytorium wejdź w **Settings**:
1. **Secrets and variables → Actions → New repository secret**
   - Name: `TP_TOKEN`
   - Secret: Twój API token z Travelpayouts
2. W tym samym miejscu przejdź na zakładkę **Variables → New repository variable**
   - Name: `TP_MARKER`
   - Value: Twój marker
3. **Pages → Build and deployment → Source: GitHub Actions**

### 3. Pierwsze uruchomienie
**Actions → „Ceny i strona” → Run workflow**. Po 5–10 minutach strona będzie pod adresem
**https://skadtaniej.pl** (wcześniej `https://woronn.github.io/skadtaniej/`). Potem odświeża się sama co 2 godziny.

Jeśli coś pójdzie nie tak, kliknij czerwony krzyżyk przy uruchomieniu w zakładce Actions.
Skopiuj komunikat błędu i wyślij go Claude'owi.

### 4. Własna domena (np. skadtaniej.pl)
1. U sprzedawcy domeny, w ustawieniach DNS, dodaj:
   - 4 rekordy **A** dla samej domeny: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - rekord **CNAME** dla `www`: `TWOJA-NAZWA.github.io`
2. Na GitHubie: **Settings → Pages → Custom domain**. Wpisz domenę i kliknij **Save**.
   Gdy GitHub skończy sprawdzanie, zaznacz **Enforce HTTPS**.

### 5. Aplikacja na telefonie (za darmo, bez App Store)
- **iPhone (Safari):** otwórz stronę → przycisk Udostępnij → „Do ekranu początkowego”
- **Android (Chrome):** otwórz stronę → menu ⋮ → „Dodaj do ekranu głównego”

## Co jest w środku
- `index.html` – strona
- `scripts/pobierz_ceny.py` – robot pobierający ceny. Na górze pliku jest lista krajów i miast wylotu (`KRAJE`). Każdy kraj zapisuje się do osobnego pliku `data/KRAJ.json`, więc strona pobiera tylko wybrany kraj.
- `.github/workflows/ceny.yml` – harmonogram: co 2 godziny pobiera ceny i publikuje stronę
- `manifest.webmanifest`, `icon-*.png` – ikona i ustawienia „aplikacji” na telefonie

## Ważne
- Ceny pochodzą z ostatnich wyszukiwań w serwisach partnerskich (pamięć podręczna Travelpayouts).
  Popularne trasy są pokryte dobrze, rzadkie trasy mogą mieć luki. Ostateczna cena jest zawsze u partnera.
- W panelu Travelpayouts sprawdź w „Statystykach”, czy kliknięcia z przycisku „Kup bilet”
  liczą się z Twoim markerem.
- Repozytorium jest publiczne, ale token jest bezpieczny, bo trzymasz go jako sekret w ustawieniach GitHuba.
