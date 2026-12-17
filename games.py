"""Granie: lista gier, czyszczenie komputera przed grą i launchery dla konkretnej gry."""
import json
import logging
import os
import re
import subprocess
import time

import core
import winapi as wa

log = logging.getLogger("snapstart")

STEAM = core.steam_exe()
STEAM_EXES = {"steam.exe", "steamwebhelper.exe", "steamservice.exe"}
NOT_GAMES = {"228980", "431960", "629520"}  # Redistributables, Wallpaper Engine, Soundpad
# Zamykane w tle oprócz programów z listy sprzątania po starcie.
EXTRA_BACKGROUND = [
    {"name": "Teams", "match": ["ms-teams.exe"]},
    {"name": "Battle.net", "match": ["Battle.net.exe"]},
    {"name": "Rockstar Launcher", "match": ["Launcher.exe"], "folder": os.path.expandvars(r"%ProgramFiles%\Rockstar Games")},
]


def _steam(appid, **k):
    # Otwiera stronę gry w bibliotece Steam, zostaje tylko kliknąć Graj.
    return core._app("Steam", STEAM, sorted(STEAM_EXES - {"steamservice.exe"}),
                     args=f"steam://nav/games/details/{appid}", always_launch=True, **k)


def _riot_client():
    try:
        with open(os.path.expandvars(r"%ProgramData%\Riot Games\RiotClientInstalls.json"), encoding="utf-8") as f:
            return os.path.normpath(json.load(f)["rc_default"])
    except (OSError, ValueError, KeyError):
        return r"C:\Riot Games\Riot Client\RiotClientServices.exe"


def epic_games():
    """Gry zainstalowane w Epic Games; otwieramy sam launcher."""
    roots = (r"%ProgramFiles%\Epic Games", r"%ProgramFiles(x86)%\Epic Games")
    exes = [os.path.expandvars(r + r"\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe") for r in roots]
    launcher = next((x for x in exes if os.path.exists(x)), None)
    folder = os.path.expandvars(r"%ProgramData%\Epic\EpicGamesLauncher\Data\Manifests")
    if not launcher or not os.path.isdir(folder):
        return []
    found = set()
    for file in os.listdir(folder):
        try:
            with open(os.path.join(folder, file), encoding="utf-8") as f:
                item = json.load(f)
        except (OSError, ValueError):
            continue
        if "games" in item.get("AppCategories", []) and os.path.isdir(item.get("InstallLocation", "")):
            found.add(item["DisplayName"])
    return [{"name": n, "apps": [core._app("Epic Games", launcher, ["epicgameslauncher.exe"])]} for n in sorted(found)]


def _installed(target):
    if target.startswith("shell:AppsFolder\\"):
        package = target.split("\\", 1)[1].split("!")[0]
        return os.path.isdir(os.path.expandvars(rf"%LOCALAPPDATA%\Packages\{package}"))
    return os.path.exists(os.path.expandvars(target))


def _special_games():
    return [
        {"name": "CS2 (FACEIT)", "apps": [
            _steam(730, zone="left"),
            core._app("FACEIT", r"%LOCALAPPDATA%\FACEIT\FACEIT-launcher.exe", ["faceit.exe", "faceit-launcher.exe"],
                      zone="right"),
            core._app("FACEIT AC", r"%ProgramFiles%\FACEIT AC\faceitclient.exe", ["faceitclient.exe"],
                      zone="none", background=True),
        ]},
        {"name": "CS2 (Steam)", "apps": [_steam(730)]},
        {"name": "VALORANT", "driver": "vgk", "apps": [
            core._app("Vanguard", r"%ProgramFiles%\Riot Vanguard\vgtray.exe", ["vgtray.exe"],
                      zone="none", background=True),
            core._app("Riot Client", _riot_client(),
                      ["riot client.exe", "riotclientservices.exe"]),
        ]},
        {"name": "Minecraft", "apps": [
            core._store("Minecraft Launcher", "Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft",
                        "minecraftlauncher.exe"),
        ]},
        {"name": "Minecraft (TLauncher)", "apps": [
            core._app("TLauncher", r"%APPDATA%\.minecraft\TLauncher.exe", ["tlauncher.exe", "javaw.exe", "java.exe"]),
        ]},
        {"name": "Minecraft (CurseForge)", "apps": [
            core._app("CurseForge", r"%LOCALAPPDATA%\Programs\CurseForge Windows\CurseForge.exe", ["curseforge.exe"]),
        ]},
        {"name": "Roblox", "apps": [
            core._store("Roblox", "ROBLOXCorporation.RobloxGDK_55nm5eh3cm0pr!Game", "robloxplayerbeta.exe"),
        ]},
    ]


def steam_installed():
    """{numer: nazwa} gier Steam; nowe pojawiają się na liście same."""
    root = os.path.join(os.path.dirname(STEAM), "steamapps")
    try:
        with open(os.path.join(root, "libraryfolders.vdf"), encoding="utf-8") as f:
            libs = [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        return {}
    found = {}
    for lib in libs:
        folder = os.path.join(lib, "steamapps")
        try:
            files = [x for x in os.listdir(folder) if re.fullmatch(r"appmanifest_\d+\.acf", x)]
        except OSError:
            continue  # np. odłączony dysk
        for file in files:
            appid = re.search(r"\d+", file)[0]
            try:
                with open(os.path.join(folder, file), encoding="utf-8") as f:
                    name = re.search(r'"name"\s+"([^"]+)"', f.read())
            except OSError:
                continue
            if name and appid not in NOT_GAMES:
                found[appid] = name[1]
    return found


def list_games():
    steam = steam_installed()
    special = [g for g in _special_games() if all(_installed(a["target"]) for a in g["apps"])
               and ("730" in steam or not g["name"].startswith("CS2"))]
    rest = sorted((name, appid) for appid, name in steam.items() if appid != "730")
    return special + epic_games() + [{"name": n, "apps": [_steam(i)]} for n, i in sorted(rest, key=lambda x: x[0].lower())]


def game_mode(mode, game):
    """Tryb Granie + launchery wybranej gry."""
    return {"name": f"{mode['name']}: {game['name']}", "apps": game["apps"] + mode["apps"]}


def driver_running(name):
    out = subprocess.run(["sc", "query", name], capture_output=True, text=True, errors="replace",
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
    return re.search(r":\s*4\s", out) is not None  # 4 = RUNNING, niezależnie od języka systemu


def cover(game):
    """Okładka z lokalnej pamięci Steama albo ''."""
    appid = next((m[1] for a in game["apps"] if (m := re.search(r"details/(\d+)", a["args"]))), None)
    if not appid:
        return ""
    for folder, _, files in os.walk(os.path.join(os.path.dirname(STEAM), "appcache", "librarycache", appid)):
        for name in ("library_600x900.jpg", "library_capsule.jpg"):
            if name in files:
                return os.path.join(folder, name)
    return ""


# ---------------------------------------------------------------- czyszczenie przed grą

def closable(cfg, mode):
    """{nazwa: opis} programów, które nie są potrzebne w tym trybie gry."""
    keep = set().union(*(core.names(a) for a in mode["apps"]))
    result = {}
    for win in wa.list_windows():
        if win.exe in keep or win.exe in STEAM_EXES:
            continue
        item = result.setdefault(core.nice_name(win), {"windows": [], "pids": [], "steam": False})
        item["windows"].append(win)
    running = wa.processes()
    for target in cfg["cleanup"]["targets"] + EXTRA_BACKGROUND:
        exes = core.names(target)
        if exes & keep:
            continue
        pids = [p for p, exe in running if exe.lower() in exes]
        if "folder" in target:
            pids = [p for p in pids if wa.process_info(p)[0].lower().startswith(target["folder"].lower())]
        if pids:
            # To samo okno mogło już trafić na listę pod inną nazwą.
            for name in [n for n, i in result.items() if any(x.exe in exes for x in i["windows"])]:
                result.setdefault(target["name"], {"windows": [], "pids": [], "steam": False})
                if name != target["name"]:
                    result[target["name"]]["windows"] += result.pop(name)["windows"]
            result.setdefault(target["name"], {"windows": [], "pids": [], "steam": False})["pids"] = pids
    if "steam.exe" not in keep and any(exe.lower() == "steam.exe" for _, exe in running):
        result["Steam"] = {"windows": [], "pids": [], "steam": True}
    return result


def _may_terminate(win):
    windir = os.environ.get("SystemRoot", r"C:\Windows").lower()
    return bool(win.path) and not win.path.lower().startswith(windir)


def close_programs(items, report, stop, wait=8, terminate=True):
    """Zamyka jak krzyżykiem. Okna, które zostały (np. pytają o zapis), nie są ubijane.

    terminate=False zamyka same okna, a programy z zasobnika zostawia w spokoju.
    """
    for name, item in items.items():
        report(f"Zamykam: {name}")
        for win in item["windows"]:
            wa.request_close(win.hwnd)
        if item["steam"]:
            subprocess.Popen([STEAM, "-shutdown"])
    end = time.monotonic() + wait
    while time.monotonic() < end and not stop.is_set():
        if not any(wa.is_alive(x.hwnd) for i in items.values() for x in i["windows"]):
            break
        stop.wait(0.3)
    if stop.is_set():
        return []
    stuck = []
    open_pids = {x.pid for x in wa.list_windows()}
    for name, item in items.items():
        if any(wa.is_alive(x.hwnd) for x in item["windows"]):
            stuck.append(name)
            log.warning("Zamykanie: %s nadal ma otwarte okno", name)
            continue
        log.info("Zamykanie: zamknięto %s", name)
        if not terminate:
            continue
        # Bez okien, ale proces żyje = schował się do zasobnika.
        for win in item["windows"]:
            if _may_terminate(win) and win.pid not in open_pids and wa.process_info(win.pid)[0] == win.path:
                wa.terminate(win.pid)
        for pid in item["pids"]:
            wa.terminate(pid)
    return stuck


def previous_windows(mode):
    """Otwarte okna niepotrzebne w trybie: (zwykłe programy, stare okna przeglądarki trybu)."""
    fresh = {core.launch_args(a) for a in mode["apps"] if core.wants_new_window(a)}
    browsers = {core.browser_of(a) for a in mode["apps"] if core.wants_new_window(a)}
    keep = set().union(*(core.names(a) for a in mode["apps"] if not core.wants_new_window(a)))
    ours = {core._opened.get(key) for key in fresh}
    others, old_tabs = {}, {}
    for win in wa.list_windows():
        if win.exe in keep or win.hwnd in ours:
            continue
        group = old_tabs if win.exe in browsers else others
        group.setdefault(core.nice_name(win), {"windows": [], "pids": [], "steam": False})["windows"].append(win)
    return others, old_tabs


def run_switch(mode, report, stop, on_app):
    """Włącza tryb i zamyka to, co było otwarte wcześniej."""
    others, old_tabs = previous_windows(mode)
    stuck = close_programs(others, report, stop, terminate=False)
    problems = core.run_mode(mode, report, stop, on_app=on_app)
    # Stare okna dopiero teraz: przeglądarka wyłączona całkiem mogłaby przywrócić stare karty.
    broken = any(a["name"] in problems for a in mode["apps"] if core.browser_of(a))
    if old_tabs and not stop.is_set() and not broken:
        stuck += close_programs(old_tabs, report, stop, terminate=False)
    return problems, f"Nadal otwarte (pewnie pyta o zapis): {', '.join(stuck)}." if stuck else ""


def run_game(mode, game, items, report, stop, on_app):
    stuck = close_programs(items, report, stop)
    problems = core.run_mode(game_mode(mode, game), report, stop, on_app=on_app)
    notes = []
    if stuck:
        notes.append(f"Nadal otwarte (pewnie pyta o zapis): {', '.join(stuck)}.")
    if game.get("driver") and not driver_running(game["driver"]):
        notes.append("Sterownik Vanguard nie działa, prawdopodobnie trzeba zrestartować komputer.")
    return problems, " ".join(notes)
