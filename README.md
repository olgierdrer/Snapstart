# SnapStart

Jedno kliknięcie otwiera aplikacje i strony, których potrzebujesz, i od razu ustawia ich okna na swoich miejscach. Osobny tryb możesz mieć do nauki, pracy, grania albo czegokolwiek innego.

## [⬇ Pobierz instalator](../../releases/latest/download/SnapStart-Setup.exe)

Działa na Windows 11, interfejs jest po polsku. Nie wymaga uprawnień administratora ani instalowania niczego więcej.

![Pierwszy krok przewodnika](obrazy/przewodnik.png)

## Instalacja

1. Pobierz i uruchom `SnapStart-Setup.exe`.
2. Windows może pokazać niebieskie okno „System Windows ochronił ten komputer”, bo program nie ma płatnego podpisu cyfrowego. Kliknij **Więcej informacji**, a potem **Uruchom mimo to**.
3. Kliknij **Dalej** i **Zainstaluj**.

Przy pierwszym uruchomieniu włączy się krótki przewodnik. Pracuje na gotowym trybie **Film na start**, który otwiera film na YouTube na połowie ekranu. Na nim zobaczysz, jak działa program i gdzie się go ustawia.

## Jak zrobić własny tryb

Najszybciej:

1. Wejdź w **Ustawienia → Nowy tryb** i nadaj mu nazwę.
2. Otwórz aplikacje i ustaw ich okna tak, jak lubisz.
3. Kliknij **Zapisz układ okien**, wybierz tryb, zaznacz okna i zapisz.

Od teraz kliknięcie trybu otworzy to samo w tych samych miejscach.

W **Ustawieniach** możesz też:

- przeciągać aplikacje po miniaturze swoich monitorów,
- włączyć **Listę zadań**: każdy tryb ma własną, z opisami i odhaczaniem,
- wpisać strony do otwarcia i wybrać profil przeglądarki (Chrome, Edge, Brave),
- włączyć **Tryb gier**, który pyta o grę, zamyka niepotrzebne programy i otwiera launcher tej gry.

![Ustawianie miejsca okna na miniaturze monitorów](obrazy/ustawienia.png)

## Dobrze wiedzieć

- **Krzyżyk tylko chowa program.** Znajdziesz go pod strzałką obok zegara. Całkiem zamkniesz go prawym przyciskiem na ikonie → **Zakończ**.
- **Start z Windows** jest wyłączony. Włączysz go w **Ustawienia → Program**. Tam też wybierzesz programy, które mają się zamykać po starcie komputera. Na początku nie jest zaznaczony żaden.
- **Nie zamykaj programów sterujących chłodzeniem** (np. NZXT CAM), jeśli nie masz pewności, że wentylatory poradzą sobie bez nich.
- **Wyczyść panel roboczy** zamyka wszystkie otwarte okna. Program, który zapyta o zapis, zostaje otwarty.
- **Ustawienia zostają na Twoim komputerze.** Program nigdzie ich nie wysyła.

## Coś nie działa?

Wciśnij `Win + R`, wpisz `%APPDATA%\SnapStart` i wyślij plik `log.txt` osobie, od której masz program. Są w nim nazwy Twoich trybów i programów.

**Aktualizacja:** pobierz nowy instalator i uruchom go, ustawienia zostaną. **Odinstalowanie:** Ustawienia Windows → Aplikacje → SnapStart.

## Dla programistów

Program jest napisany w Pythonie, a okno w HTML, CSS i JavaScript (pywebview). Uruchomienie ze źródeł:

```
pip install pywebview pystray pillow
pythonw app.pyw
```

Instalator buduje skrypt `building/zbuduj.ps1` (wymaga też PyInstallera i Inno Setup 6).
