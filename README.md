# Jednobut

Statyczna strona z Twoimi aktualnymi ogłoszeniami pojedynczych butów z OLX. Każda oferta prowadzi do aukcji na OLX.
Strona jest publikowana za darmo na GitHub Pages. OLX blokuje programy (błąd 403), więc oferty odświeża skrypt `odswiez_oferty.py` uruchamiany na komputerze z przeglądarką (patrz niżej).

## Konfiguracja (`config.json`)
- `olx_user_id` – numeryczne ID Twojego konta OLX (patrz niżej)
- `site_url` – adres strony, np. `https://jednobut.pl`
- `olx_profile_url` – link do Twojego profilu na OLX (przycisk „Wszystkie moje ogłoszenia”)

### Jak znaleźć `olx_user_id`
Najprościej: podeślij link do swojego profilu albo jednego ogłoszenia na OLX – ID da się z niego odczytać.
Bez ID strona buduje się na danych przykładowych.

## Uruchomienie lokalne
```
python3 build.py           # pobiera oferty z OLX
python3 build.py --sample  # podgląd na przykładowych danych
```
Wynik: folder `public/` – można go wrzucić na dowolny hosting.

## Publikacja na GitHub Pages (za darmo)
1. Utwórz repozytorium na GitHubie i wrzuć te pliki.
2. Settings → Pages → Source: **GitHub Actions**.
3. (Opcjonalnie) własna domena: Settings → Pages → Custom domain, np. `jednobut.pl`.

## Pozycjonowanie (SEO) – już wbudowane
- treść generowana jako statyczny HTML (Google widzi oferty od razu),
- tytuł, opis, canonical, Open Graph, `robots.txt`, `sitemap.xml`,
- dane strukturalne schema.org: lista produktów z ceną + FAQ,
- szybka, lekka strona bez bibliotek zewnętrznych.

Po publikacji: dodaj stronę do **Google Search Console** i zgłoś `sitemap.xml`.
Pomaga też własna domena ze słowem „jednobut” oraz linki do strony z mediów społecznościowych i forów (OLX nie pozwala na linki w treści ogłoszeń).

## Automatyczne odświeżanie ofert (Windows)
`odswiez_oferty.py` otwiera w tle prawdziwą przeglądarkę (Chrome / Edge / Brave), zapisuje oferty do `olx.json`, `olx2.json`, ... (usuwa niepotrzebne strony) i wysyła zmianę na GitHuba. Strona przebudowuje się sama. Gdy pobranie się nie uda, istniejące pliki zostają bez zmian.

Jednorazowo: zainstaluj Python i Git for Windows, wykonaj `git clone https://github.com/zezikking/jednobut`, a w folderze `python odswiez_oferty.py` (przy pierwszym wysłaniu Git poprosi o zalogowanie do GitHuba).

Cykliczne uruchamianie (PowerShell, w folderze repozytorium):
```
$a = New-ScheduledTaskAction -Execute "$PWD\odswiez.bat"
$t = New-ScheduledTaskTrigger -Daily -At 9am
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "Jednobut odswiez" -Action $a -Trigger $t -Settings $s
```
Log działania: `odswiez.log`.
