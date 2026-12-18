"use strict";
// Lista zadań trybu. Ten sam panel działa na ekranie trybu i w ustawieniach.
const TICK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m4 12.500 5.500 5.500L20 6.500"/></svg>';
const opened = new Set(), drafts = {}, typing = {};

const findTask = id => S.modes.flatMap(m => m.tasks).find(t => t.id === id);
const inOrder = tasks => [...tasks.filter(t => !t.done), ...tasks.filter(t => t.done)];
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const move = (el, frames, ms = 350) => el.animate(frames, { duration: calm() ? 0 : ms, easing: "cubic-bezier(.2, .8, .2, 1)" });

function todoLabel(tasks) {
  const n = tasks.filter(t => !t.done).length, few = n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14);
  if (!n) return tasks.length ? "Zrobione" : "Zadania";
  return `${n} ${n === 1 ? "zadanie" : few ? "zadania" : "zadań"}`;
}

function taskRow(t) {
  const open = opened.has(t.id);
  return `<li class="task" data-id="${esc(t.id)}" ${t.done ? "data-done" : ""} ${open ? "data-open" : ""}>
    <div class="line"><button class="check" data-do="task-done" role="checkbox" aria-checked="${t.done}" aria-label="${esc(t.title)}">
        <svg viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" rx="6"/><path d="m7 12.500 3.500 3.500L17 8.500"/></svg></button>
      <button class="title" data-do="task-open" aria-expanded="${open}"><span><em>${esc(t.title)}</em></span>
        <svg viewBox="0 0 14 14" aria-hidden="true"><path d="m2.500 5 4.500 4.500L11.500 5"/></svg></button></div>
    <div class="more" ${open ? "" : "inert"}><div>
      <textarea class="field" data-desc rows="1" maxlength="2000" spellcheck="false" placeholder="Dodaj opis" aria-label="Opis zadania">${esc(t.desc)}</textarea>
      <div class="row"><button class="link" data-do="task-rename">Zmień tytuł</button><button class="link" data-do="task-remove">Usuń</button></div>
    </div></div></li>`;
}

function todoPanel(index) {
  const { tasks } = S.modes[index], d = drafts[index] || {}, done = tasks.filter(t => t.done).length;
  return `<section class="todo" data-i="${index}" style="--i:1" aria-label="Lista zadań">
    <header><h2>Zadania</h2><span class="count" role="status">${countText(tasks)}</span>
      <button class="link" data-do="tasks-clear" ${done ? "" : "hidden"}>Usuń zrobione</button></header>
    <div class="meter"><i style="transform:scaleX(${tasks.length ? done / tasks.length : 0})"></i></div>
    <ul class="tasks">${inOrder(tasks).map(taskRow).join("")}</ul>
    <p class="hint empty" ${tasks.length ? "hidden" : ""}>Nie ma jeszcze zadań. Wpisz pierwsze poniżej.</p>
    <form class="add" ${d.title ? "data-on" : ""}><div class="row">
        <input class="field" name="title" maxlength="120" autocomplete="off" spellcheck="false" placeholder="Nowe zadanie" aria-label="Nowe zadanie" value="${esc(d.title)}">
        <button class="plus" aria-label="Dodaj zadanie"><svg viewBox="0 0 16 16"><path d="M8 1v14M1 8h14"/></svg></button></div>
      <div class="extra" ${d.title ? "" : "inert"}><div><textarea class="field" name="desc" rows="1" maxlength="2000" spellcheck="false" placeholder="Opis, jeśli potrzebny" aria-label="Opis nowego zadania">${esc(d.desc)}</textarea></div></div>
    </form></section>`;
}

const countText = tasks => tasks.length ? `${tasks.filter(t => t.done).length} z ${tasks.length}` : "";

// Licznik, pasek postępu i plakietka na ekranie głównym; same wiersze zostają, żeby nie przerwać animacji.
function refresh(panel) {
  const { tasks } = S.modes[+panel.dataset.i], done = tasks.filter(t => t.done).length;
  $(".count", panel).textContent = countText(tasks);
  $(".meter i", panel).style.transform = `scaleX(${tasks.length ? done / tasks.length : 0})`;
  $('[data-do="tasks-clear"]', panel).hidden = !done;
  $(".empty", panel).hidden = tasks.length > 0;
  home(false);
}

// Przesuwa wiersze na swoje miejsca (zrobione na dół), płynnie od starej pozycji do nowej.
function arrange(panel) {
  if (!panel.isConnected) return;
  const list = $(".tasks", panel), rows = [...list.children], focus = document.activeElement;
  const before = new Map(rows.map(r => [r, r.offsetTop]));
  let next = null;
  for (const t of inOrder(S.modes[+panel.dataset.i].tasks).reverse()) {
    const row = rows.find(r => r.dataset.id === t.id);
    if (!row) continue;
    if (row.nextElementSibling !== next) list.insertBefore(row, next);
    next = row;
  }
  if (list.contains(focus)) focus.focus({ preventScroll: true });
  for (const r of rows) {
    const dy = before.get(r) - r.offsetTop;
    if (dy) move(r, [{ transform: `translateY(${dy}px)` }, { transform: "none" }], 450);
  }
}

function dropRows(panel, ids) {
  for (const id of ids) {
    opened.delete(id);
    clearTimeout(typing[id]);
    const row = $(`.task[data-id="${id}"]`, panel);
    if (!row) continue;
    row.inert = true;
    row.style.overflow = "hidden";
    move(row, [{ height: `${row.offsetHeight}px`, opacity: 1 }, { height: 0, opacity: 0 }], 300).onfinish = () => row.remove();
  }
  const mode = S.modes[+panel.dataset.i];
  mode.tasks = mode.tasks.filter(t => !ids.includes(t.id));
  refresh(panel);
  return send(() => api.remove_tasks(ids));
}

// Zapisy idą po kolei: pywebview obsługuje każde wywołanie w osobnym wątku.
let line = Promise.resolve();
const send = job => line = line.then(job).catch(() => say("Nie udało się zapisać zadań, szczegóły są w log.txt."));
function saveTask(id, patch) {
  const t = findTask(id);
  if (!t) return;
  Object.assign(t, patch);
  send(() => api.save_task(id, patch));
}

// Ekran trybu może leżeć pod ustawieniami, więc po ich zamknięciu rysujemy jego listę od nowa.
function syncTodo() {
  const box = $(".in[data-todo]", stage);
  if (!box) return;
  const on = !!S.modes[stageMode]?.todo;
  $(".todo", box)?.remove();
  box.classList.toggle("with-todo", on);
  if (on) box.insertAdjacentHTML("beforeend", todoPanel(stageMode));
}

function revealTodo() {
  const panel = $(".todo", settings);
  if (!panel) return;
  move(panel, [{ opacity: 0, transform: "translateY(-14px)" }, { opacity: 1, transform: "none" }], 400);
  $(".add input", panel).focus({ preventScroll: true });
}

function todoView(index) {
  const m = S.modes[index];
  openStage(index, `${icon(m.icon)}<div class="in" data-todo><h1>${esc(m.name)}</h1>
    <div class="row" style="--i:2;margin-top:auto"><button class="btn" data-do="mode" data-i="${index}">Włącz tryb</button>
      <button class="btn quiet" data-do="back">Wróć do trybów</button></div></div>`);
  syncTodo();
}

function rename(row) {
  const t = findTask(row.dataset.id), title = $(".title", row);
  if ($(".rename", row)) return;
  title.hidden = true;
  title.insertAdjacentHTML("afterend", `<input class="field rename" maxlength="120" spellcheck="false" aria-label="Tytuł zadania" value="${esc(t.title)}">`);
  const input = $(".rename", row);
  let closed = false;
  const finish = keep => {
    if (closed) return;
    closed = true;
    const text = input.value.trim();
    if (keep && text && text !== t.title) {
      saveTask(t.id, { title: text });
      $("em", title).textContent = text;
      $(".check", row).setAttribute("aria-label", text);
    }
    title.hidden = false;
    input.remove();
  };
  input.onblur = () => finish(true);
  input.onkeydown = e => {
    if (e.key !== "Enter" && e.key !== "Escape") return;
    e.preventDefault();  // inaczej ten sam Enter klika jeszcze przycisk tytułu
    e.stopPropagation();  // Escape anuluje zmianę, a nie zamyka ekran
    finish(e.key === "Enter");
    title.focus();
  };
  input.select();
}

// Drugie kliknięcie potwierdza, po 3 s przycisk wraca do normy.
function sure(el, question) {
  if (el.dataset.sure) return true;
  const label = el.textContent;
  el.dataset.sure = 1;
  el.textContent = question;
  setTimeout(() => { delete el.dataset.sure; el.textContent = label; }, 3000);
  return false;
}

Object.assign(DO, {
  todo: d => todoView(+d.i),
  "task-done": (d, el) => {
    const row = el.closest(".task"), panel = el.closest(".todo"), done = !findTask(row.dataset.id).done;
    saveTask(row.dataset.id, { done });
    el.setAttribute("aria-checked", done);
    row.toggleAttribute("data-done", done);
    refresh(panel);
    setTimeout(() => arrange(panel), calm() ? 0 : 420);  // najpierw widać ptaszek, potem wiersz zjeżdża
  },
  "task-open": (d, el) => {
    const row = el.closest(".task"), open = !row.hasAttribute("data-open");
    opened[open ? "add" : "delete"](row.dataset.id);
    row.toggleAttribute("data-open", open);
    el.setAttribute("aria-expanded", open);
    $(".more", row).inert = !open;
    if (open) setTimeout(() => row.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" }), 360);
  },
  "task-rename": (d, el) => rename(el.closest(".task")),
  "task-remove": (d, el) => { if (sure(el, "Na pewno usunąć?")) dropRows(el.closest(".todo"), [el.closest(".task").dataset.id]); },
  "tasks-clear": (d, el) => {
    if (!sure(el, "Na pewno usunąć?")) return;
    const panel = el.closest(".todo");
    dropRows(panel, S.modes[+panel.dataset.i].tasks.filter(t => t.done).map(t => t.id));
  },
});

document.addEventListener("submit", async e => {
  e.preventDefault();
  const form = e.target, panel = form.closest(".todo"), index = +panel.dataset.i;
  const title = form.elements.title.value.trim(), desc = form.elements.desc.value;
  form.elements.title.focus();
  if (!title) return;
  delete drafts[index];
  form.reset();
  form.elements.title.value = form.elements.desc.value = "";
  form.removeAttribute("data-on");
  $(".extra", form).inert = true;
  await send(async () => {
    const t = (await api.add_task(index, title, desc)).at(-1);
    if (!findTask(t.id)) S.modes[index].tasks.push(t);  // inny zapis mógł już przynieść świeży stan
    if (!panel.isConnected) return;
    const list = $(".tasks", panel);
    list.insertAdjacentHTML("beforeend", taskRow(t));
    arrange(panel);
    refresh(panel);
    const row = $(`.task[data-id="${t.id}"]`, list);
    row.scrollIntoView({ block: "nearest" });
    move(row, [{ opacity: 0, transform: "translateY(16px)" }, { opacity: 1, transform: "none" }], 400);
  });
});

document.addEventListener("input", e => {
  const form = e.target.closest(".add"), id = e.target.closest(".task")?.dataset.id;
  if (form) {
    const { title, desc } = form.elements, on = !!(title.value.trim() || desc.value.trim());
    drafts[+form.closest(".todo").dataset.i] = { title: title.value, desc: desc.value };
    form.toggleAttribute("data-on", on);
    $(".extra", form).inert = !on;
  } else if (id && "desc" in e.target.dataset) {
    const desc = e.target.value;
    findTask(id).desc = desc;  // od razu, bo ustawienia mogą się w tym czasie przerysować
    clearTimeout(typing[id]);
    typing[id] = setTimeout(() => saveTask(id, { desc }), 400);
  }
});
