"""Logika: konfiguracja, sprzątanie po starcie, uruchamianie trybów i rozstawianie okien."""
import json
import logging
import os
import re
import subprocess
import sys
import time
import winreg

import winapi as wa

BASE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, "frozen", False)  # True w zainstalowanej wersji (.exe)
# Zainstalowany program trzyma ustawienia w profilu użytkownika, uruchomiony ze źródeł - obok kodu.
DATA = os.environ.get("SNAPSTART_DATA") or (os.path.join(os.environ["APPDATA"], "SnapStart") if FROZEN else BASE)
os.makedirs(DATA, exist_ok=True)
CONFIG_PATH = os.path.join(DATA, "config.json")
LOG_PATH = os.path.join(DATA, "log.txt")
log = logging.getLogger("snapstart")

# Strefy jako ułamki obszaru roboczego monitora: (x, y, szerokość, wysokość).
ZONES = {
    "max": ("Cały ekran", (0, 0, 1, 1)),
    "left": ("Lewa połowa", (0, 0, 1 / 2, 1)),
    "right": ("Prawa połowa", (1 / 2, 0, 1 / 2, 1)),
    "top": ("Górna połowa", (0, 0, 1, 1 / 2)),
    "bottom": ("Dolna połowa", (0, 1 / 2, 1, 1 / 2)),
    "left23": ("Lewe 2/3", (0, 0, 2 / 3, 1)),
    "right13": ("Prawa 1/3", (2 / 3, 0, 1 / 3, 1)),
    "top23": ("Górne 2/3", (0, 0, 1, 2 / 3)),
    "bottom13": ("Dolna 1/3", (0, 2 / 3, 1, 1 / 3)),
    "top13": ("Górna 1/3", (0, 0, 1, 1 / 3)),
    "mid13": ("Środkowa 1/3", (0, 1 / 3, 1, 1 / 3)),
    "tl": ("Lewa górna ćwiartka", (0, 0, 1 / 2, 1 / 2)),
    "tr": ("Prawa górna ćwiartka", (1 / 2, 0, 1 / 2, 1 / 2)),
    "bl": ("Lewa dolna ćwiartka", (0, 1 / 2, 1 / 2, 1 / 2)),
    "br": ("Prawa dolna ćwiartka", (1 / 2, 1 / 2, 1 / 2, 1 / 2)),
    "custom": ("Zapisana pozycja", None),
    "min": ("Zminimalizowane", None),
    "none": ("Nie ustawiaj", None),
}


def _app(name, target, match, monitor="main", zone="max", args="", **extra):
    return {"name": name, "target": target, "args": args, "match": match, "monitor": monitor, "zone": zone, **extra}


def _store(name, aumid, exe, **k):
    return _app(name, "shell:AppsFolder\\" + aumid, [exe], **k)


# Ładniejsze nazwy niż sam plik .exe.
NICE_NAMES = {"chrome.exe": "Chrome", "msedge.exe": "Edge", "brave.exe": "Brave", "firefox.exe": "Firefox",
              "code.exe": "VS Code", "code - insiders.exe": "VS Code Insiders", "windowsterminal.exe": "Terminal",
              "steamwebhelper.exe": "Steam", "ms-teams.exe": "Teams", "olk.exe": "Outlook", "todo.exe": "To Do",
              "notepad.exe": "Notatnik", "explorer.exe": "Eksplorator plików", "claude.exe": "Claude",
              "discord.exe": "Discord", "spotify.exe": "Spotify", "medal.exe": "Medal"}

STARTER_URL = "https://www.youtube.com/shorts/PfbQbFmDVs4"

# Programy, które warto zamykać razem z ich procesami pomocniczymi.
KNOWN_CLEANUP = [
    {"name": "NZXT CAM", "match": ["NZXT CAM.exe"]},
    {"name": "GIGABYTE Control Center", "match": ["GCC.exe"]},
    {"name": "Glorious CORE", "match": ["Glorious Core.exe"]},
    {"name": "Medal", "match": ["Medal.exe", "MedalEncoder.exe"]},
    {"name": "FACEIT", "match": ["FACEIT.exe", "FACEIT-launcher.exe"]},
    {"name": "Epic Games", "match": ["EpicGamesLauncher.exe", "EpicWebHelper.exe"]},
    {"name": "Steam", "match": ["steam.exe", "steamwebhelper.exe"]},
    {"name": "Riot Client", "match": ["RiotClientServices.exe", "Riot Client.exe"]},
    {"name": "Edge", "match": ["msedge.exe"], "only_background": True},
    {"name": "Chrome", "match": ["chrome.exe"], "only_background": True},
    {"name": "Roblox", "match": ["RobloxPlayerBeta.exe"]},
    {"name": "OneDrive", "match": ["OneDrive.exe"]},
]
COOLING = re.compile(r"nzxt|gcc|gigabyte|icue|corsair|armoury|msi center|fan ?control|afterburner|coolermaster", re.I)
# Zabezpieczenia i anti-cheaty: nigdy nie proponujemy ich zamykania.
NEVER_CLOSE = {"securityhealthsystray.exe", "vgtray.exe", "faceitclient.exe", "pythonw.exe", "python.exe",
               "snapstart.exe"}


# ---------------------------------------------------------------- konfiguracja

def load_config():
    if not os.path.exists(CONFIG_PATH):
        cfg = first_config()
        save_config(cfg)
        return cfg
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg):
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)


def names(entry):
    return {m.lower() for m in entry["match"]}


# ---------------------------------------------------------------- przeglądarki: profile i strony

# Wszystkie działają na silniku Chromium, więc mają te same przełączniki. Kolejność = co wolimy.
BROWSERS = {
    "chrome.exe": ("Chrome", "ChromeHTML", r"%LOCALAPPDATA%\Google\Chrome\User Data"),
    "msedge.exe": ("Edge", "MSEdgeHTM", r"%LOCALAPPDATA%\Microsoft\Edge\User Data"),
    "brave.exe": ("Brave", "BraveHTML", r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data"),
}


def _reg(root, key, name=""):
    try:
        with winreg.OpenKey(root, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return ""


def find_exe(exe):
    """Ścieżka programu zarejestrowanego w Windows (App Paths) albo ''."""
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        path = _reg(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}").strip('"')
        if path and os.path.exists(path):
            return path
    return ""


def browser_app(**k):
    """Domyślna przeglądarka, a gdy jej nie obsługujemy - pierwsza znaleziona. Edge jest w każdym Windows 11."""
    prog = _reg(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId")
    for exe in sorted(BROWSERS, key=lambda exe: not prog.startswith(BROWSERS[exe][1])):
        path = find_exe(exe)
        if path:
            return _app(BROWSERS[exe][0], path, [exe], **k)
    return None


def browser_of(app):
    return next((exe for exe in BROWSERS if exe in names(app)), None)


def browser_profiles():
    """{przeglądarka: {folder profilu: nazwa widoczna w przeglądarce}}."""
    result = {}
    for exe, (_, _, folder) in BROWSERS.items():
        try:
            with open(os.path.join(os.path.expandvars(folder), "Local State"), encoding="utf-8") as f:
                cache = json.load(f)["profile"]["info_cache"]
            result[exe] = {key: info.get("name", key) for key, info in cache.items()}
        except (OSError, ValueError, KeyError):
            result[exe] = {}
    return result


# ---------------------------------------------------------------- konfiguracja nowego użytkownika

def starter_mode():
    """Przykładowy tryb, na którym pracuje przewodnik."""
    app = browser_app(zone="right", urls=[STARTER_URL])
    return {"name": "Film na start", "icon_id": "film", "color": "#ff5436", "starter": True,
            "apps": [app] if app else []}


def first_config():
    return {"cleanup": {"delay_seconds": 10, "watch_seconds": 180, "targets": []},
            "modes": [starter_mode()], "close_previous": False, "tray": True, "tour_done": False}


def clean_urls(text):
    urls = [line.strip() for line in text.splitlines() if line.strip()]
    return [u if re.match(r"https?://", u, re.I) else "https://" + u for u in urls]


def wants_new_window(app):
    return browser_of(app) is not None and bool(app.get("profile") or app.get("urls"))


def launch_args(app):
    if not wants_new_window(app):
        return app.get("args", "")
    args = [f"--profile-directory={app['profile']}"] if app.get("profile") else []
    return subprocess.list2cmdline(args + ["--new-window"] + app.get("urls", []))


# ---------------------------------------------------------------- sprzątanie po starcie

def run_cleanup(cfg, protected, report, stop):
    """Zamyka każdy program z listy po `delay_seconds` od jego pojawienia się.

    Każdy program zamykany jest tylko raz, więc jeśli później włączysz go sam, zostanie.
    `protected()` zwraca nazwy procesów wybranego trybu - tych nie ruszamy.
    """
    delay, first_seen, closed = cfg["delay_seconds"], {}, []
    waiting = list(cfg["targets"])
    end = time.monotonic() + cfg["watch_seconds"]
    while waiting and time.monotonic() < end and not stop.is_set():
        running = {}
        for pid, exe in wa.processes():
            running.setdefault(exe.lower(), []).append(pid)
        now, keep = time.monotonic(), protected()
        for target in list(waiting):
            name, exes = target["name"], names(target)
            pids = [p for e in exes for p in running.get(e, [])]
            if not pids:
                continue
            if now - first_seen.setdefault(name, now) < delay:
                continue
            waiting.remove(target)
            if exes & keep:
                log.info("Sprzątanie: %s zostaje, jest w wybranym trybie", name)
                continue
            if target.get("only_background") and any(x.exe in exes for x in wa.list_windows()):
                log.info("Sprzątanie: %s zostaje, ma otwarte okno", name)
                continue
            for pid in pids:
                wa.terminate(pid)
            time.sleep(0.3)
            left = {pid for pid, exe in wa.processes() if exe.lower() in exes} & set(pids)
            if left:
                log.warning("Sprzątanie: nie udało się zamknąć %s (pid %s)", name, sorted(left))
                report(f"Nie udało się zamknąć: {name}")
            else:
                closed.append(name)
                log.info("Sprzątanie: zamknięto %s", name)
                report(f"Zamknięto: {name}")
        stop.wait(1)
    return closed


# ---------------------------------------------------------------- uruchamianie trybu

def launch(app):
    target = os.path.expandvars(app["target"])
    if target.startswith("shell:"):
        os.startfile(target)
        return
    if not os.path.exists(target):
        raise FileNotFoundError(f"brak pliku {target}")
    os.startfile(target, "open", launch_args(app), os.path.dirname(target))


def target_rect(app):
    work = wa.monitor_by_key(app.get("monitor", "main")).work
    frac = app.get("rect") if app["zone"] == "custom" else ZONES[app["zone"]][1]
    if not frac:
        return None
    left, top = round(work[0] + frac[0] * work[2]), round(work[1] + frac[1] * work[3])
    right = round(work[0] + (frac[0] + frac[2]) * work[2])
    bottom = round(work[1] + (frac[1] + frac[3]) * work[3])
    return left, top, right - left, bottom - top


def apply_layout(app, hwnd):
    zone = app["zone"]
    if zone == "min":
        wa.minimize(hwnd)
    elif zone != "none":
        rect = target_rect(app)
        if rect:
            wa.place(hwnd, rect, maximize=zone == "max")


def layout_ok(app, hwnd):
    zone = app["zone"]
    if zone == "none":
        return True
    if zone in ("min", "max"):
        return wa.window_state(hwnd) == zone
    rect = target_rect(app)
    return rect is None or all(abs(a - b) <= 2 for a, b in zip(rect, wa.visible_rect(hwnd)))


SPLASH_WAIT = 15   # tyle czekamy, aż ekran ładowania zmieni się w prawdziwe okno
SETTLE = 6         # tyle pilnujemy okna po ustawieniu
_opened = {}       # okna przeglądarek otwarte przez program: argumenty -> uchwyt


def run_mode(mode, report, stop, timeout=60, on_app=lambda i, state: None):
    """Uruchamia brakujące aplikacje i ustawia okna. Zwraca listę problemów.

    on_app(numer, stan) dostaje "start", "ok" albo "bad" dla każdej aplikacji.
    """
    tracks = [{"app": a, "hwnd": None, "placed": 0.0, "seen": {}, "fixed": False, "done": False}
              for a in mode["apps"]]
    problems = []
    windows = wa.list_windows()
    used = set()
    running = {exe.lower() for _, exe in wa.processes()}
    for i, t in enumerate(tracks):
        app = t["app"]
        in_background = not any(x.exe in names(app) for x in windows) and names(app) & running
        if in_background and (app.get("background") or app["zone"] == "min"):
            t["done"] = True  # już działa w tle i tak ma zostać
            on_app(i, "ok")
            continue
        if wants_new_window(app):
            # Przeglądarka z innymi kartami to nie to okno; używamy tylko tego, które sami otworzyliśmy.
            key = launch_args(app)
            win = next((x for x in windows if x.hwnd == _opened.get(key) and x.hwnd not in used), None)
            t["key"], t["ignore"] = key, {x.hwnd for x in windows}
        else:
            win = next((x for x in windows if x.exe in names(app) and x.hwnd not in used), None)
        if win:
            used.add(win.hwnd)
            t["reserved"] = win.hwnd
            if not app.get("always_launch"):
                continue
        try:
            launch(app)
            report(f"Uruchamiam: {app['name']}")
            t["done"] = app.get("background", False)
            on_app(i, "ok" if t["done"] else "start")
        except OSError as e:
            log.error("Nie uruchomiono %s: %s", app["name"], e)
            problems.append(app["name"])
            t["done"] = True
            on_app(i, "bad")

    end = time.monotonic() + timeout
    while not stop.is_set() and time.monotonic() < end and not all(t["done"] for t in tracks):
        windows, now = wa.list_windows(), time.monotonic()
        # Okna już przypisane lub zarezerwowane nie mogą trafić do innej pozycji trybu.
        taken = {h for t in tracks for h in (t["hwnd"], t.get("reserved")) if h}
        for i, t in enumerate(tracks):
            if t["done"]:
                continue
            app, hwnd = t["app"], t["hwnd"]
            if hwnd and wa.is_alive(hwnd):
                if not t["fixed"] and now - t["placed"] > 1.5:
                    t["fixed"] = True  # część aplikacji sama przywraca starą pozycję po starcie
                    if not layout_ok(app, hwnd):
                        apply_layout(app, hwnd)
                if now - t["placed"] > SETTLE:
                    t["done"] = True
                continue
            t["hwnd"] = None
            own = t.pop("reserved", None)
            for win in windows:
                if win.exe not in names(app) or (win.hwnd in taken and win.hwnd != own):
                    continue
                if win.hwnd in t.get("ignore", ()) and win.hwnd != own:
                    continue
                since = t["seen"].setdefault(win.hwnd, now)
                if not wa.is_resizable(win.hwnd) and now - since < SPLASH_WAIT and win.hwnd != own:
                    continue
                apply_layout(app, win.hwnd)
                t.update(hwnd=win.hwnd, placed=now, fixed=False)
                taken.add(win.hwnd)
                if "key" in t:
                    _opened[t["key"]] = win.hwnd
                log.info("Ustawiono %s (%s)", app["name"], app["zone"])
                report(f"Ustawiono: {app['name']}")
                on_app(i, "ok")
                break
        stop.wait(0.4)

    if not stop.is_set():
        for i, t in enumerate(tracks):
            if not t["done"] and not t["hwnd"]:
                problems.append(t["app"]["name"])
                on_app(i, "bad")
    return problems


# ---------------------------------------------------------------- zapis układu i dodawanie aplikacji

def describe_launch(path, aumid=""):
    """Zamienia ścieżkę działającego procesu na sposób uruchomienia odporny na aktualizacje."""
    if aumid and "\\windowsapps\\" in path.lower():
        return "shell:AppsFolder\\" + aumid, ""
    folder, exe = os.path.split(path)
    updater = os.path.join(os.path.dirname(folder), "Update.exe")
    if re.match(r"app-\d", os.path.basename(folder)) and os.path.exists(updater):
        return updater, f"--processStart {exe}"
    return path, ""


def nice_name(win):
    return NICE_NAMES.get(win.exe) or os.path.splitext(os.path.basename(win.path))[0]


def steam_exe():
    path = _reg(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamExe")
    return os.path.normpath(path) if path else r"C:\Program Files (x86)\Steam\steam.exe"


def app_from_window(win):
    if win.exe == "steamwebhelper.exe":  # okno Steama należy do procesu pomocniczego
        return _app("Steam", steam_exe(), ["steamwebhelper.exe", "steam.exe"], args="steam://open/main")
    target, args = describe_launch(win.path, win.aumid)
    return _app(nice_name(win), target, [win.exe], args=args)


def app_from_file(path):
    exe = os.path.basename(path)
    target, args = describe_launch(os.path.normpath(path))
    return _app(os.path.splitext(exe)[0], target, [exe.lower()], args=args)


def capture_position(app, hwnd):
    mon, state = wa.window_monitor(hwnd), wa.window_state(hwnd)
    app["monitor"] = mon.key
    app.pop("rect", None)
    if state != "normal":
        app["zone"] = state
        return
    x, y, cx, cy = wa.visible_rect(hwnd)
    mx, my, mw, mh = mon.work
    app["zone"] = "custom"
    app["rect"] = [round(v, 5) for v in ((x - mx) / mw, (y - my) / mh, cx / mw, cy / mh)]


def capture_into(mode, windows):
    """Zapisuje pozycje wybranych okien w trybie; nowe aplikacje dopisuje."""
    free = list(mode["apps"])
    for win in windows:
        app = next((a for a in free if win.exe in names(a)), None)
        if app:
            free.remove(app)
        else:
            app = app_from_window(win)
            mode["apps"].append(app)
        capture_position(app, win.hwnd)


# ---------------------------------------------------------------- autostart

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "SnapStart" if FROZEN else "SnapStartDev"


def autostart_enabled():
    return bool(_reg(winreg.HKEY_CURRENT_USER, RUN_KEY, RUN_NAME))


def set_autostart(enabled):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            cmd = [sys.executable] if FROZEN else [pythonw, os.path.join(BASE, "app.pyw")]
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd + ["--startup"]))
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


def _autostart_exes():
    """Pliki .exe z autostartu Windows, bez wyłączonych w Menedżerze zadań."""
    approved = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
    places = [(winreg.HKEY_CURRENT_USER, RUN_KEY, "Run"), (winreg.HKEY_LOCAL_MACHINE, RUN_KEY, "Run"),
              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32")]
    windir = os.environ["SystemRoot"].lower()
    for root, key, flag in places:
        try:
            with winreg.OpenKey(root, key) as k:
                values = [winreg.EnumValue(k, i)[:2] for i in range(winreg.QueryInfoKey(k)[1])]
        except OSError:
            continue
        for name, command in values:
            state = _reg(root, rf"{approved}\{flag}", name)
            if state and state[0] & 1:  # nieparzysty pierwszy bajt = wyłączony
                continue
            command = os.path.expandvars(str(command))
            real = re.search(r'--processStart\s+"?([^\s"]+\.exe)', command, re.I)
            path = re.match(r'"([^"]+\.exe)"|(.+?\.exe)', command, re.I)
            if path and not (path[1] or path[2]).lower().startswith(windir):
                yield real[1] if real else os.path.basename(path[1] or path[2])


def cleanup_choices(cfg):
    """Programy, które można zamykać po starcie: {nazwa: (wpis, czy włączony)}."""
    running = {exe.lower() for _, exe in wa.processes()}
    by_exe = {exe: t for t in KNOWN_CLEANUP for exe in names(t)}
    found = [t for t in KNOWN_CLEANUP if names(t) & running and not t.get("only_background")]
    for exe in _autostart_exes():
        nice = NICE_NAMES.get(exe.lower()) or os.path.splitext(exe)[0]
        found.append(by_exe.get(exe.lower()) or {"name": nice, "match": [exe]})
    result = {t["name"]: (t, False) for t in found if not names(t) & NEVER_CLOSE}
    result.update({t["name"]: (t, True) for t in cfg["cleanup"]["targets"]})
    return result
