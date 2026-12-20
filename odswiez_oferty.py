#!/usr/bin/env python3
"""Jednobut - automatyczne odswiezanie ofert z OLX.

OLX blokuje zwykle programy (blad 403), wiec skrypt uruchamia prawdziwa przegladarke
(Chrome / Edge / Brave) w trybie bez okna, zapisuje odpowiedz API do olx.json, olx2.json, ...
i wysyla zmiane na GitHuba (git). GitHub sam przebuduje strone.

Uzycie (w folderze repozytorium):
    python odswiez_oferty.py            # pobierz, zapisz, wyslij na GitHuba
    python odswiez_oferty.py --bez-git  # tylko pobierz i zapisz pliki
    python odswiez_oferty.py --force    # pozwol zapisac pusta liste ofert

Zmienna OLX_BROWSER moze wskazac wlasna przegladarke (pelna sciezka do .exe).
Tylko biblioteka standardowa Pythona.
"""
import datetime as dt
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
API = os.environ.get("OLX_API") or "https://www.olx.pl/api/v1/offers/?offset={off}&limit=50&user_id={uid}"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
MAX_PAGES = 10  # do 500 ofert


def log(*a):
    print(dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def browsers():
    """Lista przegladarek do wyprobowania (najpierw wskazana, potem zainstalowane)."""
    found = []
    if os.environ.get("OLX_BROWSER"):
        found.append(os.environ["OLX_BROWSER"])
    roots = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    rel = [r"Google\Chrome\Application\chrome.exe",
           r"Microsoft\Edge\Application\msedge.exe",
           r"BraveSoftware\Brave-Browser\Application\brave.exe"]
    found += [str(Path(r) / x) for r in roots if r for x in rel if (Path(r) / x).exists()]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "brave-browser"):
        p = shutil.which(name)
        if p:
            found.append(p)
    return list(dict.fromkeys(found))


def parse(text):
    """Wyciaga JSON z tego, co zwrocila przegladarka (strona HTML z <pre>{...}</pre>)."""
    if text.lstrip().startswith("<"):
        text = html.unescape(text)
    data = json.loads(text[text.index("{"):text.rindex("}") + 1])
    if not isinstance(data.get("data"), list):
        raise ValueError("brak listy 'data' w odpowiedzi")
    return data


def fetch_page(browser, url):
    # osobny, tymczasowy profil - dzieki temu dziala, nawet gdy Twoja przegladarka jest otwarta
    prof = tempfile.mkdtemp(prefix="jednobut-")
    try:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
               "--no-default-browser-check", f"--user-data-dir={prof}", f"--user-agent={UA}",
               "--disable-blink-features=AutomationControlled",
               "--virtual-time-budget=8000", "--dump-dom", url]
        r = subprocess.run(cmd, capture_output=True, timeout=90)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return parse(out)
    except Exception as ex:
        head = " ".join(out.split())[:160]
        raise RuntimeError(f"odpowiedz nie wyglada na dane OLX ({ex}). Poczatek: {head!r}")


def fetch_all(uid):
    errors = []
    for br in browsers():
        try:
            pages, off = [], 0
            for _ in range(MAX_PAGES):
                d = fetch_page(br, API.format(off=off, uid=uid))
                pages.append(d)
                if len(d["data"]) < 50:
                    break
                off += 50
            log(f"OK: {sum(len(p['data']) for p in pages)} ofert, przegladarka: {br}")
            return pages
        except Exception as ex:
            errors.append(f"{br}: {ex}")
            log("Blad:", errors[-1])
    sys.exit("Nie udalo sie pobrac ofert zadna przegladarka. Pliki NIE zostaly zmienione.\n"
             + "\n".join(errors))


def save(pages, force):
    total = sum(len(p["data"]) for p in pages)
    old = len(list(ROOT.glob("olx*.json")))
    if total == 0 and old and not force:
        sys.exit("Lista ofert jest pusta - to wyglada na blad, wiec jej nie zapisuje. "
                 "Jesli naprawde sprzedales wszystko, uruchom z --force.")
    names = []
    for i, p in enumerate(pages):
        name = "olx.json" if i == 0 else f"olx{i + 1}.json"
        (ROOT / name).write_text(json.dumps(p, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        names.append(name)
    for f in ROOT.glob("olx*.json"):  # usun stare, niepotrzebne strony (np. olx2.json)
        if f.name not in names:
            f.unlink()
            log("Usunieto stary plik", f.name)
    return names


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)} nie powiodl sie:\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


def publish():
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        sys.exit("Brak git albo folder nie jest repozytorium (git clone ...). Pliki zapisane, ale nie wyslane.")
    git("add", "-A", "olx*.json")
    if not git("status", "--porcelain", "--", "olx*.json"):
        log("Bez zmian - nic do wyslania.")
        return
    git("commit", "-m", "Aktualizacja ofert " + dt.date.today().isoformat())
    git("pull", "--rebase", "--autostash", check=False)
    git("push", "origin", "HEAD")
    log("Wyslano na GitHuba - strona przebuduje sie w kilka minut.")


def main():
    force = "--force" in sys.argv
    pages = fetch_all(CFG["olx_user_id"])
    save(pages, force)
    if "--bez-git" not in sys.argv:
        publish()


if __name__ == "__main__":
    main()
