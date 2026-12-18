"""SnapStart - okno wyboru, do czego teraz używasz komputera (interfejs w folderze ui)."""
import json
import logging
import os
import queue
import sys
import threading
import uuid
from pathlib import Path

import core
import games
import winapi as wa

TITLE = "SnapStart"
INSTANCE = "SnapStart" if core.FROZEN else "SnapStartDev"  # obie wersje mogą działać obok siebie
UI = Path(core.BASE) / "ui"
COLORS = ["#f5b800", "#2d6bff", "#00a79d", "#ff5436", "#7b3ff2", "#ece4d4", "#ff7eb6", "#4cae3a"]
ICONS = {"📚": "book", "💼": "case", "💻": "code", "🎬": "film", "🎮": "pad"}
APP_FIELDS = {"name", "monitor", "zone", "profile", "urls"}
OPTIONS = {"close_previous", "tray"}
TASK_LIMITS = {"title": 120, "desc": 2000}
log = logging.getLogger("snapstart")


class Api:
    """Metody bez podkreślenia są dostępne z JavaScriptu jako pywebview.api.*"""

    def __init__(self):
        self._cfg = core.load_config()
        self._lock = threading.RLock()
        self._events = queue.Queue()
        self._window = self._tray = self._hwnd = None
        self._visible = True
        self._quitting = False
        self._mode_stop = threading.Event()
        self._cleanup_stop = threading.Event()
        self._cleanup = None
        self._protected = frozenset()
        self._status = "Wybierz tryb, a otworzę aplikacje i ustawię okna."

    # ------------------------------------------------ stan

    def state(self):
        with self._lock:
            modes = [{
                "name": m["name"], "games": bool(m.get("games")), "starter": bool(m.get("starter")),
                "apps": m["apps"], "todo": bool(m.get("todo")), "tasks": m.get("tasks", []),
                "color": m.get("color") or COLORS[i % len(COLORS)],
                "icon": m.get("icon_id") or ICONS.get(m.get("icon"), "star"),
            } for i, m in enumerate(self._cfg["modes"])]
            return json.loads(json.dumps({
                "modes": modes, "colors": COLORS, "status": self._status,
                "zones": [{"key": k, "label": z[0], "rect": z[1]} for k, z in core.ZONES.items()],
                "monitors": [{"key": m.key, "label": m.label, "work": m.work} for m in wa.monitors()],
                "profiles": core.browser_profiles(), "tour": not self._cfg.get("tour_done", True),
                "options": {"close_previous": self._cfg.get("close_previous", False),
                            "tray": self._cfg.get("tray", True), "autostart": core.autostart_enabled()},
            }))

    def _save(self):
        core.save_config(self._cfg)
        if self._tray:
            self._tray.update_menu()
        return self.state()

    def _emit(self, kind, **data):
        self._events.put({"type": kind, **data})

    def _set_status(self, text):
        self._status = text
        self._emit("status", text=text)

    # ------------------------------------------------ tryby i gry

    def start(self, index):
        mode = self._cfg["modes"][index]
        if mode.get("games"):
            self._show()
            self._emit("games", index=index)
        elif self._cfg.get("close_previous", False) and not mode.get("starter"):
            self._run(index, mode, lambda *cb: games.run_switch(mode, *cb))
        else:
            self._run(index, mode, lambda report, stop, on_app: (
                core.run_mode(mode, report, stop, on_app=on_app), ""))

    def games(self, index):
        mode, keep = self._cfg["modes"][index], set(self._cfg.get("game_keep", []))
        covers = [(g["name"], games.cover(g)) for g in games.list_games()]
        return {"games": [{"name": n, "cover": Path(c).as_uri() if c else ""} for n, c in covers],
                "programs": [{"name": n, "close": n not in keep}
                             for n in sorted(games.closable(self._cfg, mode), key=str.lower)]}

    def start_game(self, index, name, programs):
        """programs: {nazwa: czy zamknąć} - dokładnie to, co było widać w oknie."""
        mode = self._cfg["modes"][index]
        game = next(g for g in games.list_games() if g["name"] == name)
        with self._lock:
            keep = set(self._cfg.get("game_keep", [])) - set(programs)
            keep |= {n for n, close in programs.items() if not close}
            self._cfg["game_keep"] = sorted(keep)
            core.save_config(self._cfg)
        full = games.game_mode(mode, game)
        items = {n: i for n, i in games.closable(self._cfg, full).items() if programs.get(n)}
        self._run(index, full, lambda *cb: games.run_game(mode, game, items, *cb))

    def _run(self, index, mode, job):
        """Wykonuje job w tle; nowy tryb przerywa poprzedni."""
        self._mode_stop.set()
        self._mode_stop = stop = threading.Event()
        self._protected = frozenset().union(*(core.names(a) for a in mode["apps"]))
        name = mode["name"]
        log.info("Tryb: %s", name)
        self._emit("run", index=index, name=name, apps=[a["name"] for a in mode["apps"]])

        def report(text):
            if not stop.is_set():
                self._set_status(text)

        def on_app(i, state):
            if not stop.is_set():
                self._emit("app", index=i, state=state)

        def work():
            try:
                problems, note = job(report, stop, on_app)
            except Exception:
                log.exception("Błąd trybu")
                problems, note = [], "Coś poszło nie tak, szczegóły są w log.txt."
            if stop.is_set():
                return
            text = f"Tryb {name} gotowy" + (f", ale bez: {', '.join(problems)}." if problems else ".")
            self._set_status(f"{text} {note}".strip())
            self._emit("done", ok=not problems and not note, text=self._status)
            if not self._visible:
                self._notify(self._status)

        threading.Thread(target=work, daemon=True).start()

    def clear(self):
        """Zamyka wszystkie otwarte okna; programy w zasobniku działają dalej."""
        self._mode_stop.set()  # trwający tryb nie może otwierać okien w trakcie czyszczenia
        self._mode_stop = stop = threading.Event()
        log.info("Czyszczenie panelu roboczego")

        def report(text):
            if not stop.is_set():
                self._set_status(text)

        def work():
            try:
                items, _ = games.previous_windows({"apps": []})
                stuck = games.close_programs(items, report, stop, terminate=False)
                report("Nie ma otwartych okien do zamknięcia." if not items
                       else f"Nadal otwarte (pewnie pyta o zapis): {', '.join(stuck)}." if stuck
                       else "Panel roboczy wyczyszczony.")
            except Exception:
                log.exception("Błąd czyszczenia")
                report("Coś poszło nie tak, szczegóły są w log.txt.")

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------ edycja

    def save_mode(self, index, patch):
        with self._lock:
            mode = self._cfg["modes"][index]
            if str(patch.get("name", "x")).strip():
                mode.update({k: str(v).strip() for k, v in patch.items() if k in {"name", "color", "icon_id"}})
            for key in {"games", "todo"} & set(patch):
                mode[key] = bool(patch[key])
            return self._save()

    def add_mode(self):
        with self._lock:
            modes = self._cfg["modes"]
            modes.append({"name": "Nowy tryb", "icon_id": "star", "color": COLORS[len(modes) % len(COLORS)],
                          "apps": []})
            return self._save()

    def delete_mode(self, index):
        with self._lock:
            del self._cfg["modes"][index]
            return self._save()

    # Zadania mają własne id, więc zapis trafia w dobre miejsce także po usunięciu innego trybu.

    def add_task(self, index, title, desc=""):
        with self._lock:
            tasks = self._cfg["modes"][index].setdefault("tasks", [])
            title = str(title).strip()[:TASK_LIMITS["title"]]
            if title:
                tasks.append({"id": uuid.uuid4().hex, "title": title,
                              "desc": str(desc).strip()[:TASK_LIMITS["desc"]], "done": False})
                core.save_config(self._cfg)
            return [dict(t) for t in tasks]

    def save_task(self, task_id, patch):
        with self._lock:
            task = next((t for m in self._cfg["modes"] for t in m.get("tasks", []) if t["id"] == task_id), None)
            if not task:
                return
            if "done" in patch:
                task["done"] = bool(patch["done"])
            if str(patch.get("title", "")).strip():
                task["title"] = str(patch["title"]).strip()[:TASK_LIMITS["title"]]
            if "desc" in patch:
                task["desc"] = str(patch["desc"]).strip()[:TASK_LIMITS["desc"]]
            core.save_config(self._cfg)

    def remove_tasks(self, ids):
        with self._lock:
            for mode in self._cfg["modes"]:
                if "tasks" in mode:
                    mode["tasks"] = [t for t in mode["tasks"] if t["id"] not in ids]
            core.save_config(self._cfg)

    def save_app(self, index, number, patch):
        with self._lock:
            app = self._cfg["modes"][index]["apps"][number]
            patch = {k: v for k, v in patch.items() if k in APP_FIELDS}
            if "urls" in patch:
                patch["urls"] = core.clean_urls(patch["urls"])
            if patch.get("zone") in core.ZONES and (patch["zone"] != "custom" or "rect" in app) or "zone" not in patch:
                app.update(patch)
            return self._save()

    def remove_app(self, index, number):
        with self._lock:
            del self._cfg["modes"][index]["apps"][number]
            return self._save()

    def add_file(self, index):
        import webview
        picked = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Programy (*.exe)",))
        with self._lock:
            if picked:
                self._cfg["modes"][index]["apps"].append(core.app_from_file(picked[0]))
            return self._save()

    def windows(self, index):
        known = set().union(*(core.names(a) for a in self._cfg["modes"][index]["apps"]))
        return [{"id": str(x.hwnd), "title": x.title, "exe": x.exe, "on": x.exe in known} for x in wa.list_windows()]

    def capture(self, index, ids):
        with self._lock:
            chosen = [x for x in wa.list_windows() if str(x.hwnd) in ids]
            core.capture_into(self._cfg["modes"][index], chosen)
            return self._save()

    def set_option(self, name, value):
        with self._lock:
            if name == "autostart":
                core.set_autostart(value)
            elif name in OPTIONS:
                self._cfg[name] = bool(value)
            return self._save()

    def cleanup_list(self):
        choices = core.cleanup_choices(self._cfg)
        return [{"name": n, "on": on, "cooling": bool(core.COOLING.search(" ".join([n, *t["match"]])))}
                for n, (t, on) in sorted(choices.items(), key=lambda x: x[0].lower())]

    def set_cleanup(self, name, on):
        with self._lock:
            target = core.cleanup_choices(self._cfg).get(name, (None,))[0]
            rest = [t for t in self._cfg["cleanup"]["targets"] if t["name"] != name]
            self._cfg["cleanup"]["targets"] = rest + [target] if on and target else rest
            core.save_config(self._cfg)

    # ------------------------------------------------ przewodnik

    def tour_mode(self):
        """Przewodnik potrzebuje przykładowego trybu, więc odtwarza go, gdy został usunięty."""
        with self._lock:
            if not any(m.get("starter") and m["apps"] and not m.get("games") for m in self._cfg["modes"]):
                self._cfg["modes"].append(core.starter_mode())
            return self._save()

    def tour_done(self):
        with self._lock:
            self._cfg["tour_done"] = True
            core.save_config(self._cfg)

    def tour_dock(self, side):
        """Przewodnik staje po przeciwnej stronie niż przeglądarka, żeby było widać jedno i drugie."""
        if self._hwnd:
            wa.dock(self._hwnd, side)

    # ------------------------------------------------ okno i zasobnik

    def minimize(self):
        self._window.minimize()

    def close(self):
        busy = self._cleanup and self._cleanup.is_alive()
        if not self._cfg.get("tray", True) and not busy:
            self._quit()
            return
        self._visible = False
        self._window.hide()
        if not self._cfg.get("tray_hint"):
            with self._lock:
                self._cfg["tray_hint"] = True
                core.save_config(self._cfg)
            self._notify("Działam dalej w tle. Kliknij tę ikonę, żeby wrócić.")

    def quit(self):
        self._quit()

    def _show(self):
        self._visible = True
        self._window.show()
        if self._hwnd:
            wa.to_front(self._hwnd)

    def _quit(self):
        self._quitting = True
        self._mode_stop.set()
        self._cleanup_stop.set()
        if self._tray:
            self._tray.stop()
        self._window.destroy()

    def _notify(self, text):
        try:
            self._tray.notify(text, TITLE)
        except Exception:
            log.exception("Nie udało się pokazać powiadomienia")

    def _on_closing(self):
        """Alt+F4 albo zamknięcie z paska zadań."""
        if self._quitting:
            return True
        # Osobny wątek: pywebview czeka tu na nas, trzymając wątek okna.
        threading.Thread(target=self.close, daemon=True).start()
        return False

    def _start_tray(self):
        import pystray
        from PIL import Image
        item, sep = pystray.MenuItem, pystray.Menu.SEPARATOR

        def starter(i):  # pystray nie przyjmuje funkcji z dodatkowymi argumentami
            return lambda: self.start(i)

        def entries():
            yield item("Otwórz", lambda: self._show(), default=True)
            yield sep
            for i, m in enumerate(list(self._cfg["modes"])):
                yield item(m["name"].replace("&", "&&"), starter(i))
            yield sep
            yield item("Zakończ", lambda: threading.Thread(target=self._quit, daemon=True).start())

        self._tray = pystray.Icon(INSTANCE, Image.open(UI / "icon.ico"), TITLE, pystray.Menu(entries))
        self._tray.run_detached()

    # ------------------------------------------------ wątki w tle

    def _start_cleanup(self):
        if not self._cfg["cleanup"]["targets"]:
            return
        self._set_status("Czekam na programy z autostartu i zamykam zbędne…")

        def work():
            try:
                closed = core.run_cleanup(self._cfg["cleanup"], lambda: self._protected, self._set_status,
                                          self._cleanup_stop)
                self._set_status(f"Autostart posprzątany, zamknięto programów: {len(closed)}.")
            except Exception:
                log.exception("Błąd sprzątania")
                self._set_status("Błąd sprzątania, szczegóły są w log.txt.")

        self._cleanup = threading.Thread(target=work, daemon=True)
        self._cleanup.start()

    def _pump(self):
        """Jedyny wątek, który wysyła zdarzenia do interfejsu - dzięki temu zachowują kolejność."""
        self._window.events.loaded.wait()
        while not self._quitting:
            event = self._events.get()
            try:
                self._window.evaluate_js(f"window.onPython && window.onPython({json.dumps(event)})")
            except Exception:
                if not self._quitting:
                    log.exception("Nie wysłano zdarzenia do okna")

    def _listen(self, signal):
        while wa.wait_signal(signal) and not self._quitting:
            self._show()

    def _listen_quit(self, signal):
        wa.wait_signal(signal)
        if not self._quitting:
            self._quit()


def build(api, signal):
    """Tworzy okno i podłącza zdarzenia. Osobno od main(), żeby dało się to testować."""
    import webview
    wa.set_app_id(INSTANCE)
    width, height = wa.window_size(1120, 700)
    api._window = window = webview.create_window(
        TITLE, (UI / "index.html").as_uri(), js_api=api, width=width, height=height, resizable=False,
        frameless=True, easy_drag=False, background_color="#141414")
    window.events.closing += api._on_closing

    def shown():
        try:
            # Tylko WinAPI: właściwości .NET zmieniane z tego wątku potrafią zablokować okno.
            api._hwnd = wa.own_window(TITLE)
            wa.set_icon(api._hwnd, str(UI / "icon.ico"))
            wa.round_corners(api._hwnd)
            wa.dock(api._hwnd, "")
        except Exception:
            log.exception("Nie ustawiono wyglądu ramki")

    window.events.shown += shown

    def started():
        api._start_tray()
        threading.Thread(target=api._pump, daemon=True).start()
        threading.Thread(target=api._listen, args=(signal,), daemon=True).start()
        threading.Thread(target=api._listen_quit, args=(wa.create_signal(f"{INSTANCE}_quit"),), daemon=True).start()
        if "--startup" in sys.argv:
            api._start_cleanup()

    return started


def has_webview2():
    import winreg
    client = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    places = ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\{client}"),
              (winreg.HKEY_CURRENT_USER, rf"Software\{client}"))
    return any(core._reg(root, key, "pv") not in ("", "0.0.0.0") for root, key in places)


def main():
    logging.basicConfig(filename=core.LOG_PATH, encoding="utf-8", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    wa.set_dpi_aware()
    if "--quit" in sys.argv:  # używa tego instalator przed aktualizacją i odinstalowaniem
        if wa.send_signal(f"{INSTANCE}_quit"):
            wa.wait_released(f"{INSTANCE}_single_instance", 10)
        return
    if not has_webview2():
        wa.message(TITLE, "Brakuje składnika Microsoft Edge WebView2, który rysuje okno programu.\n\n"
                          "Pobierz go ze strony Microsoftu i uruchom program ponownie:\n"
                          "https://developer.microsoft.com/microsoft-edge/webview2/")
        return
    lock = wa.acquire_single_instance(f"{INSTANCE}_single_instance")
    if not lock:
        if not wa.send_signal(f"{INSTANCE}_show"):
            wa.focus_window(TITLE)
        return
    try:
        import webview
        started = build(Api(), wa.create_signal(f"{INSTANCE}_show"))
        webview.start(started)
    except Exception:
        log.exception("Program się wysypał")
        raise


if __name__ == "__main__":
    main()
