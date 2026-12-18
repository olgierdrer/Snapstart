"use strict";
// Rysunki: wypełnione kształty w jednym kolorze, używane duże na panelach i małe w ustawieniach.
const ICONS = {
  book: '<path d="M3 4c3-1 6-1 8.3.8V21C9 19.400 6 19.300 3 20zM21 4c-3-1-6-1-8.300.8V21c2.300-1.600 5.300-1.700 8.300-1z"/>',
  case: '<path fill-rule="evenodd" d="M8 6V4.500A2.500 2.500 0 0 1 10.500 2h3A2.500 2.500 0 0 1 16 4.500V6h4a2 2 0 0 1 2 2v4.500h-7.500V11h-5v1.500H2V8a2 2 0 0 1 2-2zm2 0h4V4.500a.5.5 0 0 0-.5-.5h-3a.5.5 0 0 0-.5.5zM2 14.500h7.500V16h5v-1.500H22V19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z"/>',
  code: '<path fill-rule="evenodd" d="M4 3h16a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm2.200 5L4.800 9.400 7.900 12.500l-3.100 3.100L6.200 17l4.500-4.500zM12 15v2h7v-2z"/>',
  film: '<path d="M2.500 7.200 20.300 2.500l1.100 3.900L3.500 11.100zM3 12h18.500v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  pad: '<path fill-rule="evenodd" d="M7 6h10c3.200 0 4.600 3.200 5 7.500.3 3.500-.6 5.500-2.500 5.500-2 0-2.600-3-4.500-3H9c-1.900 0-2.500 3-4.500 3C2.600 19 1.700 17 2 13.500 2.400 9.200 3.800 6 7 6zm0 3v1.500H5.500v2H7V14h2v-1.500h1.500v-2H9V9zm9.500 0a1.200 1.200 0 1 0 0 2.400 1.200 1.200 0 0 0 0-2.400zm-1.800 2.800a1.200 1.200 0 1 0 0 2.400 1.200 1.200 0 0 0 0-2.400z"/>',
  doc: '<path fill-rule="evenodd" d="M5 2h9l6 6v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm2 9v2h9v-2zm0 4v2h6v-2z"/>',
  music: '<path d="M8 4.500 21 2v13.500a3.500 3.500 0 1 1-2.500-3.350V7l-8 1.600v9.900A3.500 3.500 0 1 1 8 15.150z"/>',
  star: '<path d="m12 2 3 6.700 7.200.8-5.400 4.900 1.500 7.200L12 18l-6.300 3.600 1.500-7.200L1.800 9.500 9 8.700z"/>',
};
const MARK = '<svg class="mark" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path class="ok" d="m7.500 12.500 3 3 6-7"/><path class="bad" d="m8.500 8.500 7 7M15.500 8.500l-7 7"/></svg>';
const WORDS = { start: "uruchamiam", ok: "gotowe", bad: "nie udało się" };

const $ = (s, root = document) => root.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const icon = k => `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">${ICONS[k] || ICONS.star}</svg>`;
const stage = $("#stage"), settings = $("#settings"), capture = $("#capture");
let S, api, tab = 0, sel = 0, gameList = null, stageMode = -1, drag = null, timer = 0, clearTimer = 0;

function paint(hex) {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  const light = (r * 299 + g * 587 + b * 114) / 1000 > 135;
  return `--c:${esc(hex)};--on:${light ? "#141414" : "#fff"};--shade:color-mix(in srgb,${esc(hex)} 80%,#000)`;
}

// ---------- ekran główny
function home(animate) {
  $("#modes").innerHTML = S.modes.map((m, i) => `
    <div class="mode" data-i="${i}" style="${paint(m.color)};--i:${i}${animate ? "" : ";animation:none"}">
      <button class="hit" data-do="mode" data-i="${i}" aria-label="${esc(m.name)}"></button>
      ${icon(m.icon)}<h2>${esc(m.name)}</h2>
      <ul>${(m.games ? ["Wybór gry"] : []).concat(m.apps.map(a => a.urls?.length ? `${a.name}, strony: ${a.urls.length}` : a.name))
        .map(t => `<li>${esc(t)}</li>`).join("")}</ul>
      ${m.todo ? `<button class="badge" data-do="todo" data-i="${i}" title="Pokaż zadania bez włączania trybu">${TICK}<span>${todoLabel(m.tasks)}</span></button>` : ""}
    </div>`).join("");
}

function openStage(index, html) {
  const fresh = stage.hidden;
  clearTimeout(timer);
  stageMode = index;
  stage.style.cssText = paint(S.modes[index].color);
  if (fresh) {
    const r = $(`.mode[data-i="${index}"]`)?.getBoundingClientRect(), b = $("#modes").getBoundingClientRect();
    if (r) stage.style.setProperty("--from", `0 ${Math.max(0, b.right - r.right)}px 0 ${Math.max(0, r.left)}px`);
  }
  stage.innerHTML = html;
  stage.hidden = false;
  if (fresh) stage.offsetWidth;  // wymusza stan początkowy animacji
  stage.classList.add("open");
}

function closeStage() {
  if (stage.contains(document.activeElement)) document.activeElement.blur();  // zapisuje wpisywane pole
  stage.classList.remove("open", "busy");
  gameList = null;
  timer = setTimeout(() => { stage.hidden = true; stage.innerHTML = ""; }, 520);
}

function runView({ index, name, apps }) {
  closeSettings();
  gameList = null;
  openStage(index, `${icon(S.modes[index].icon)}<div class="in" data-todo>
    <h1>${esc(name)}</h1>
    <ul class="apps" style="--i:1">${apps.map(a => `<li>${MARK}<span>${esc(a)}</span> <small></small></li>`).join("")}</ul>
    <p class="note" style="--i:2" role="status"></p>
    <div class="row" style="--i:3"><button class="btn" data-do="close">Schowaj okno</button>
      <button class="btn quiet" data-do="back">Wróć do trybów</button></div></div>`);
  syncTodo();
  stage.classList.add("busy");
}

// ---------- gry
async function gamesView(index) {
  closeSettings();
  openStage(index, `<div class="in"><div class="head"><h1>W co gramy?</h1>
    <input id="find" placeholder="Szukaj gry" aria-label="Szukaj gry"><button class="btn quiet" data-do="back">Wróć</button></div>
    <div class="covers" id="covers" style="--i:1"></div><div class="kill" id="kill" style="--i:2"></div></div>`);
  const data = await api.games(index);
  if (stageMode !== index || !$("#covers")) return;
  gameList = data;
  covers();
  $("#kill").innerHTML = data.programs.length ? `Przed grą zamknę zaznaczone. Kliknij, żeby coś zostawić:
    <div class="row">${data.programs.map((p, i) => `<button class="chip" data-do="keep" data-i="${i}" aria-pressed="${p.close}">${esc(p.name)}</button>`).join("")}</div>` : "";
  $("#find").focus();
}

function covers() {
  const q = $("#find").value.trim().toLowerCase();
  const found = gameList.games.filter(g => g.name.toLowerCase().includes(q));
  $("#covers").innerHTML = found.map(g => `<button class="game" data-do="game" data-name="${esc(g.name)}">${g.cover
    ? `<img src="${esc(g.cover)}" alt=""><em class="${g.name.includes("(") ? "always" : ""}">${esc(g.name)}</em>` : esc(g.name)}</button>`).join("") || "Nie ma takiej gry.";
}

// ---------- ustawienia
function openSettings() { drawSettings(); settings.classList.add("open"); settings.inert = false; }
function closeSettings() {
  if (settings.contains(document.activeElement)) document.activeElement.blur();  // zapisuje wpisywane pole
  if (settings.classList.contains("open")) syncTodo();
  settings.classList.remove("open");
  settings.inert = true;
}
const press = on => `aria-pressed="${!!on}"`;

function drawSettings() {
  const m = S.modes[tab];
  settings.style.cssText = m ? paint(m.color) : "";
  const scroll = $(".pane")?.scrollTop || 0;
  settings.innerHTML = `<nav class="tabs">
    ${S.modes.map((x, i) => `<button data-do="tab" data-i="${i}" aria-current="${i === tab}" style="${paint(x.color)}">${icon(x.icon)}${esc(x.name)}</button>`).join("")}
    <button data-do="add-mode">+ Nowy tryb</button>
    <button class="sep" data-do="tab" data-i="-1" aria-current="${tab < 0}" style="--c:var(--line);--on:var(--ink)">Program</button>
    <button data-do="settings-close">← Wróć</button></nav>
    <div class="pane">${m ? modePane(m) : programPane()}</div>`;
  $(".pane").scrollTop = scroll;
  if (m) drawMap(); else drawCleanup();
}

function modePane(m) {
  sel = Math.min(sel, m.apps.length - 1);
  if (sel < 0 && m.apps.length) sel = 0;
  return `<div class="row"><input class="field name" data-set="mode-name" maxlength="40" aria-label="Nazwa trybu" value="${esc(m.name)}">
      ${S.colors.map(c => `<button class="sw" data-do="color" data-c="${c}" style="--c:${c}" ${press(c === m.color)} aria-label="Kolor ${c}"></button>`).join("")}</div>
    <div class="row" style="gap:4px">${Object.keys(ICONS).map(k => `<button class="ic" data-do="icon" data-k="${k}" ${press(k === m.icon)} aria-label="Ikona ${k}">${icon(k)}</button>`).join("")}</div>
    <div class="pair"><label class="switch slim"><span>Tryb gier<small>Po kliknięciu pyta o grę i przed nią zamyka niepotrzebne programy.</small></span>
      <input type="checkbox" role="switch" data-set="mode-games" ${m.games ? "checked" : ""}></label>
    <label class="switch slim"><span>Lista zadań<small>Osobna lista rzeczy do zrobienia w tym trybie.</small></span>
      <input type="checkbox" role="switch" data-set="mode-todo" ${m.todo ? "checked" : ""}></label></div>
    ${m.todo ? todoPanel(tab) : ""}
    <div class="desk"><div><div id="map"></div>
      <p class="hint">Przeciągnij aplikację w wybrane miejsce monitora.</p></div>
      <div class="props">${m.apps[sel] ? props(m.apps[sel]) : '<p class="hint">Ten tryb nie ma jeszcze aplikacji.</p>'}</div></div>
    <div class="list">${m.apps.map((a, i) => `<button data-do="pick" data-i="${i}" ${press(i === sel)}>${esc(a.name)}</button>`).join("")}</div>
    <div class="row"><button class="btn main" data-do="try">Wypróbuj</button>
      <button class="btn" data-do="capture-open">Dodaj z otwartych okien</button>
      <button class="btn" data-do="add-file">Dodaj plik .exe</button>
      <button class="btn danger" data-do="delete-mode">Usuń tryb</button></div>`;
}

function props(a) {
  const opt = (v, t, cur) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(t)}</option>`;
  const browser = Object.keys(S.profiles).find(b => a.match.some(x => x.toLowerCase() === b));
  return `<label>Monitor<select class="field" data-set="monitor">${S.monitors.map(x => opt(x.key, x.label, a.monitor)).join("")}
      ${S.monitors.some(x => x.key === a.monitor) ? "" : opt(a.monitor, "Odłączony monitor", a.monitor)}</select></label>
    <label>Miejsce<select class="field" data-set="zone">${S.zones.filter(z => z.key !== "custom" || a.rect).map(z => opt(z.key, z.label, a.zone)).join("")}</select></label>
    ${browser ? `<label>Profil przeglądarki<select class="field" data-set="profile">${opt("", "Bez wyboru", a.profile || "")}
      ${Object.entries(S.profiles[browser]).map(([k, n]) => opt(k, n, a.profile)).join("")}</select></label>
      <label>Strony, każda w osobnej linii<textarea class="field" data-set="urls" spellcheck="false">${esc((a.urls || []).join("\n"))}</textarea></label>` : ""}
    <div><button class="btn danger" data-do="remove-app">Usuń z trybu</button></div>`;
}

function programPane() {
  const sw = (k, t, d) => `<label class="switch"><span>${t}<small>${d}</small></span><input type="checkbox" role="switch" data-set="option" data-k="${k}" ${S.options[k] ? "checked" : ""}></label>`;
  return `<h1 style="font-size:32px">Program</h1><div class="switches">
    ${sw("autostart", "Uruchamiaj z Windows", "Po zalogowaniu pokaże wybór trybu i zamknie zbędne programy z autostartu.")}
    ${sw("close_previous", "Zamykaj poprzednie karty i okna", "Przy zmianie trybu zamknie wszystko, czego nowy tryb nie używa. Tryb gier ma własną listę.")}
    ${sw("tray", "Krzyżyk chowa do zasobnika", "Program działa dalej w tle, a ikonę znajdziesz pod strzałką obok zegara.")}</div>
    <div><h2 style="font-size:22px">Zamykaj po starcie Windows</h2>
      <p class="hint" id="cleanup-hint" style="margin:6px 0 12px">Zaznaczone programy zamknę 10 sekund po tym, jak same się włączą. Działa razem z „Uruchamiaj z Windows”.</p>
      <div class="list" id="cleanup"></div></div>
    <div class="row"><button class="btn" data-do="tour">Pokaż przewodnik</button>
      <button class="btn" data-do="quit">Zakończ program</button></div>`;
}

async function drawCleanup() {
  const items = await api.cleanup_list(), box = $("#cleanup");
  if (!box) return;
  box.innerHTML = items.map(p => `<button data-do="cleanup" data-name="${esc(p.name)}" data-cooling="${p.cooling}" ${press(p.on)}>${esc(p.name)}</button>`).join("")
    || '<p class="hint">W autostarcie nie ma programów do zamykania.</p>';
}

// ---------- mapa monitorów
const zoneRect = a => a.zone === "custom" ? a.rect : S.zones.find(z => z.key === a.zone)?.rect;
function layout() {
  const w = S.monitors.map(m => m.work), box = $("#map");
  const x0 = Math.min(...w.map(r => r[0])), y0 = Math.min(...w.map(r => r[1]));
  const W = Math.max(...w.map(r => r[0] + r[2])) - x0, H = Math.max(...w.map(r => r[1] + r[3])) - y0;
  const k = Math.min(box.clientWidth / W, box.clientHeight / H);
  return Object.fromEntries(S.monitors.map(m => [m.key, [(m.work[0] - x0) * k, (m.work[1] - y0) * k, m.work[2] * k, m.work[3] * k]]));
}
const css = ([x, y, w, h]) => `left:${x}px;top:${y}px;width:${w}px;height:${h}px`;
const inside = ([x, y, w, h], [a, b, c, d]) => [x + a * w + 4, y + b * h + 4, c * w - 8, d * h - 8];

function drawMap() {
  const L = layout(), apps = S.modes[tab].apps;
  $("#map").innerHTML = S.monitors.map(m => `<div class="mon" data-k="${esc(m.key)}" style="${css(L[m.key])}"></div>`).join("")
    + apps.map((a, i) => {
      const r = zoneRect(a), mon = L[a.monitor] || L.main;
      return r && mon ? `<button class="tile" data-i="${i}" ${press(i === sel)} style="${css(inside(mon, r))}">${esc(a.name)}</button>` : "";
    }).join("");
}

function zoneAt(px, py, tall) {
  if (tall) return px < .18 || px > .82 ? "max" : ["top13", "top", "mid13", "bottom", "bottom13"][Math.min(4, Math.floor(py * 5))];
  const v = py < .28 ? "t" : py > .72 ? "b" : "", h = px < .28 ? "l" : px > .72 ? "r" : "";
  return v && h ? v + h : v ? { t: "top", b: "bottom" }[v] : h ? { l: "left", r: "right" }[h] : "max";
}

settings.addEventListener("pointerdown", e => {
  const tile = e.target.closest(".tile");
  if (tile) drag = { i: +tile.dataset.i, tile, x: e.clientX, y: e.clientY, on: false };
});
addEventListener("pointermove", e => {
  if (!drag) return;
  if (!drag.on && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
  drag.on = true;
  drag.tile.classList.add("drag");
  const b = $("#map").getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
  const hit = Object.entries(layout()).find(([, r]) => x >= r[0] && x <= r[0] + r[2] && y >= r[1] && y <= r[1] + r[3]);
  document.querySelectorAll(".mon").forEach(m => m.classList.toggle("over", m.dataset.k === hit?.[0]));
  drag.drop = null;
  if (!hit) return $("#ghost")?.remove();
  const [key, r] = hit, zone = zoneAt((x - r[0]) / r[2], (y - r[1]) / r[3], r[3] > r[2]);
  const z = S.zones.find(q => q.key === zone);
  if (!$("#ghost")) $("#map").insertAdjacentHTML("beforeend", '<div id="ghost"></div>');
  $("#ghost").style.cssText = css(inside(r, z.rect));
  $("#ghost").textContent = z.label;
  drag.drop = { monitor: key, zone };
});
addEventListener("pointerup", async () => {
  if (!drag) return;
  const d = drag;
  drag = null;
  sel = d.i;
  if (d.drop) S = await api.save_app(tab, d.i, d.drop);
  drawSettings();
  if (d.drop) tell({ type: "moved" });
});

// ---------- zapis układu
async function openCapture() {
  const index = settings.classList.contains("open") && tab >= 0 ? tab : 0;
  capture.innerHTML = `<h2 style="font-size:28px">Zapisz układ okien</h2>
    <p class="hint" style="margin:10px 0 14px">Ustaw okna tak, jak lubisz, i zaznacz te, które mają należeć do trybu.</p>
    <select class="field" id="cap-mode" aria-label="Tryb">${S.modes.map((m, i) => `<option value="${i}" ${i === index ? "selected" : ""}>${esc(m.name)}</option>`).join("")}</select>
    <div class="wins"></div><div class="row"><button class="btn main" data-do="capture-save">Zapisz układ</button>
    <button class="btn" data-do="capture-refresh">Odśwież listę</button><button class="btn" data-do="capture-close">Anuluj</button></div>`;
  capture.showModal();
  $("#cap-mode").onchange = listWindows;
  await listWindows();
}
async function listWindows() {
  const wins = await api.windows(+$("#cap-mode").value);
  $(".wins").innerHTML = wins.map(w => `<label><input type="checkbox" value="${esc(w.id)}" ${w.on ? "checked" : ""}><span>${esc(w.title)}</span><small>${esc(w.exe)}</small></label>`).join("")
    || '<p class="hint">Nie ma otwartych okien.</p>';
}

// ---------- akcje
const redraw = state => { S = state; home(false); if (settings.classList.contains("open")) drawSettings(); };
const say = text => { $("#status").textContent = text; $("#status").title = text; };
const DO = {
  mode: d => api.start(+d.i),
  back: closeStage,
  clear: (d, el) => {
    const label = "Wyczyść panel roboczy", sure = d.sure;
    clearTimeout(clearTimer);
    const reset = () => { delete el.dataset.sure; el.textContent = label; };
    if (!sure) {  // drugie kliknięcie potwierdza, po 4 s przycisk wraca do normy
      el.dataset.sure = 1;
      el.textContent = "Zamknąć wszystkie okna?";
      clearTimer = setTimeout(reset, 4000);
      return;
    }
    reset();
    if (!stage.hidden) closeStage();
    api.clear();
  },
  game: d => { const p = gameList.programs; api.start_game(stageMode, d.name, Object.fromEntries(p.map(x => [x.name, x.close]))); },
  keep: (d, el) => { const p = gameList.programs[+d.i]; p.close = !p.close; el.setAttribute("aria-pressed", p.close); },
  settings: () => settings.classList.contains("open") ? closeSettings() : openSettings(),
  "settings-close": closeSettings,
  tab: d => { tab = +d.i; sel = 0; drawSettings(); },
  pick: d => { sel = +d.i; drawSettings(); },
  color: async d => redraw(await api.save_mode(tab, { color: d.c })),
  icon: async d => redraw(await api.save_mode(tab, { icon_id: d.k })),
  "add-mode": async () => { const s = await api.add_mode(); tab = s.modes.length - 1; sel = 0; redraw(s); $(".name").select(); },
  "delete-mode": async (d, el) => {
    if (!el.dataset.sure) { el.dataset.sure = 1; el.textContent = "Na pewno usunąć?"; return; }
    if (!stage.hidden) closeStage();  // numery trybów się przesuną
    const s = await api.delete_mode(tab); tab = Math.min(tab, s.modes.length - 1); sel = 0; redraw(s);
  },
  "remove-app": async () => redraw(await api.remove_app(tab, sel)),
  "add-file": async () => { const n = S.modes[tab].apps.length, s = await api.add_file(tab); if (s.modes[tab].apps.length > n) sel = n; redraw(s); },
  try: () => api.start(tab),
  "capture-open": openCapture, "capture-refresh": listWindows, "capture-close": () => capture.close(),
  "capture-save": async () => {
    const ids = [...capture.querySelectorAll(".wins input:checked")].map(x => x.value), i = +$("#cap-mode").value;
    if (!ids.length) return;
    redraw(await api.capture(i, ids));
    capture.close();
    say(`Zapisano układ trybu ${S.modes[i].name}, okien: ${ids.length}.`);
  },
  cleanup: async (d, el) => {
    const on = el.getAttribute("aria-pressed") !== "true";
    if (on && d.cooling === "true" && !d.sure) {
      el.dataset.sure = 1;
      $("#cleanup-hint").textContent = `${d.name} może sterować chłodzeniem komputera. Kliknij jeszcze raz, jeśli na pewno chcesz go zamykać, i sprawdź potem temperatury.`;
      return;
    }
    await api.set_cleanup(d.name, on);
    drawCleanup();
  },
  minimize: () => api.minimize(), close: () => api.close(), quit: () => api.quit(),
};
document.addEventListener("click", e => {
  const el = e.target.closest("[data-do]");
  if (el) DO[el.dataset.do](el.dataset, el);
});
document.addEventListener("input", e => { if (e.target.id === "find" && gameList) covers(); });
document.addEventListener("change", async e => {
  const key = e.target.dataset.set, v = e.target.value;
  if (!key) return;
  if (key === "option") S = await api.set_option(e.target.dataset.k, e.target.checked);
  else if (key === "mode-games") redraw(await api.save_mode(tab, { games: e.target.checked }));
  else if (key === "mode-todo") { redraw(await api.save_mode(tab, { todo: e.target.checked })); revealTodo(); }
  else if (key === "mode-name") redraw(await api.save_mode(tab, { name: v }));
  else {
    // Zakładkę i aplikację zapamiętujemy od razu: kliknięcie innej zmienia je, zanim zapis się skończy.
    const [t, n] = [tab, sel];
    S = await api.save_app(t, n, { [key]: v });
    home(false);
    if (key !== "urls" && t === tab && n === sel) drawSettings();
  }
});
document.addEventListener("keydown", e => {
  if (e.key !== "Escape" || capture.open) return;
  if (settings.classList.contains("open")) closeSettings(); else if (!stage.hidden) closeStage();
});

const tell = detail => document.dispatchEvent(new CustomEvent("py", { detail }));
window.onPython = e => {
  if (!S) return;
  if (e.type === "status") { say(e.text); if ($(".note") && stage.classList.contains("busy")) $(".note").textContent = e.text; }
  if (e.type === "run") runView(e);
  if (e.type === "games") gamesView(e.index);
  if (e.type === "app") { const li = stage.querySelectorAll(".apps li")[e.index]; if (li) { li.dataset.s = e.state; $("small", li).textContent = WORDS[e.state]; } }
  if (e.type === "done") { stage.classList.remove("busy"); if ($(".note")) $(".note").textContent = e.text; }
  tell(e);
};

async function init() {
  api = window.pywebview.api;
  S = await api.state();
  say(S.status);
  home(true);
  if (S.tour) setTimeout(() => startTour(), 1100);
}
if (window.pywebview?.api?.state) init(); else addEventListener("pywebviewready", init);
