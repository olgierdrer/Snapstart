"use strict";
// Przewodnik: prowadzi po prawdziwym programie na przykładowym trybie "Film na start".
const tourBox = $("#tour");
let step = -1, steps = [], follow = 0;

function tourSteps(i) {
  const inSettings = t => () => { if (!stage.hidden) closeStage(); tab = t; sel = 0; openSettings(); };
  const atHome = () => { closeSettings(); if (!stage.hidden) closeStage(); };
  return [
    { title: "Cześć! Pokażę Ci, jak to działa", text: "Tryb to zestaw aplikacji i stron, które otwierasz jednym kliknięciem, od razu ustawionych na swoich miejscach. Masz już jeden przykładowy. Zajmie to około 2 minut.", before: atHome, next: "Zaczynamy" },
    { at: `.mode[data-i="${i}"]`, title: "Włącz swój pierwszy tryb", text: "Kliknij ten panel. Otworzę przeglądarkę z filmem i ustawię ją na prawej połowie ekranu.", before: atHome, on: "run" },
    { at: "#stage .apps", title: "Tu widać, co się dzieje", text: "Kółko oznacza uruchamianie, a ptaszek, że okno stoi na swoim miejscu. Jeśli film nie ruszy sam, kliknij go. YouTube może też zapytać o pliki cookie." },
    { at: "#map", title: "Zmień miejsce okna", text: "To miniatura Twoich monitorów. Złap przeglądarkę i przeciągnij ją na lewą stronę.", before: inSettings(i), on: "moved" },
    { at: ".props", title: "Wybierz, co się otwiera", text: "Tutaj wpisujesz strony, każdą w osobnej linii, i wybierasz profil przeglądarki. Zmiany zapisują się same.", before: inSettings(i) },
    { at: '[data-do="try"]', title: "Sprawdź zmianę", text: "Kliknij „Wypróbuj”, a okno przeskoczy w nowe miejsce.", before: inSettings(i), on: "run" },
    { at: "#stage .apps", title: "I o to chodzi", text: "Tak samo ustawisz każdą aplikację. Teraz zobacz, jak zrobić własny tryb." },
    { at: '[data-do="add-mode"]', title: "Dodaj własne tryby", text: "Na przykład Nauka, Praca albo Granie. Nadaj nazwę, kolor i ikonę, a potem dodaj aplikacje. Dla gier włącz w trybie przełącznik „Tryb gier”.", before: inSettings(i) },
    { at: '.bar [data-do="capture-open"]', title: "Najszybszy sposób", text: "Otwórz i ustaw okna ręcznie, tak jak lubisz, a potem kliknij tutaj. Program zapamięta aplikacje i ich miejsca.", before: atHome },
    { at: '.bar [data-do="clear"]', title: "Czysty ekran", text: "Ten przycisk zamyka wszystkie otwarte okna, ale najpierw o to zapyta. Programy z niezapisaną pracą mogą poprosić o zapis.", before: atHome },
    { at: ".switches", title: "Start z Windows i praca w tle", text: "Tu włączysz uruchamianie razem z Windows. Krzyżyk tylko chowa program: znajdziesz go pod strzałką obok zegara.", before: inSettings(-1) },
    { title: "Gotowe!", text: "Przykładowy tryb możesz zmienić albo usunąć. Przewodnik uruchomisz ponownie w Ustawieniach, w zakładce „Program”.", before: atHome, next: "Zakończ" },
  ];
}

async function startTour() {
  S = await api.tour_mode();
  home(false);
  steps = tourSteps(S.modes.findIndex(m => m.starter && m.apps.length && !m.games));
  tourBox.hidden = false;
  api.tour_dock("left");
  go(0);
  cancelAnimationFrame(follow);
  track();
}

function go(n) {
  step = n;
  if (n >= steps.length) return endTour();
  const s = steps[n];
  s.before?.();
  if (s.at) $(s.at)?.scrollIntoView({ block: "nearest" });
  $(".card").innerHTML = `<i style="width:${Math.round((n + 1) / steps.length * 100)}%"></i><h2>${s.title}</h2><p>${s.text}</p>
    <div class="row"><button class="skip" data-do="tour-end">Zakończ przewodnik</button>
    <button class="btn" data-do="tour-next">${s.on ? "Pomiń krok" : s.next || "Dalej"}</button></div>`;
}

function endTour() {
  tourBox.hidden = true;
  step = -1;
  api.tour_done();
  api.tour_dock("");
}

// Panele się animują i przerysowują, więc podświetlenie co klatkę sprawdza, gdzie jest cel.
function track() {
  if (step < 0) return;
  const spot = $(".spot"), card = $(".card"), W = innerWidth, H = innerHeight, cw = card.offsetWidth, ch = card.offsetHeight;
  const r = steps[step].at && $(steps[step].at)?.getBoundingClientRect();
  const set = (el, o) => { for (const k in o) { const v = Math.round(o[k]) + "px"; if (el.style[k] !== v) el.style[k] = v; } };
  if (!r || !r.width) {
    set(spot, { left: W / 2, top: H / 2, width: 0, height: 0 });
    set(card, { left: (W - cw) / 2, top: (H - ch) / 2 });
  } else {
    const p = 6, clamp = (v, max) => Math.max(12, Math.min(v, max - 12));
    set(spot, { left: r.left - p, top: r.top - p, width: r.width + 2 * p, height: r.height + 2 * p });
    let x, y = clamp(r.top, H - ch);
    if (r.right + cw + 34 < W) x = r.right + 22;
    else if (r.left - cw - 34 > 0) x = r.left - cw - 22;
    else {
      x = clamp(r.left, W - cw);
      y = r.bottom + ch + 34 < H ? r.bottom + 22 : r.top - ch - 34 > 0 ? r.top - ch - 22 : H - ch - 12;
    }
    set(card, { left: x, top: y });
  }
  follow = requestAnimationFrame(track);
}

document.addEventListener("py", e => {
  if (step < 0) return;
  if (e.detail.type === "run") {
    const app = S.modes[e.detail.index]?.apps[0];
    api.tour_dock(app?.zone === "left" ? "right" : "left");
  }
  if (steps[step].on === e.detail.type) go(step + 1);
});
Object.assign(DO, { tour: startTour, "tour-next": () => go(step + 1), "tour-end": endTour });
