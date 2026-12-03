import { hydrateIcons, icon } from "./icons.js";
import { markdown, esc } from "./md.js";
import { renderChart, fmt, sparkline } from "./charts.js";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const els = {
  app: $("#app"), main: $("#main"), scroll: $("#scroll"), page: $("#page"), title: $("#pageTitle"), sub: $("#pageSub"),
  input: $("#input"), composer: $("#composer"), send: $("#sendBtn"), topStrip: $("#topStrip"), statusStrip: $("#statusStrip"),
  statusText: $("#statusText"), chatList: $("#chatList"), popover: $("#popover"), modal: $("#modal"), sheet: $("#sheet"),
  modelChip: $("#modelChip"), modelLabel: $("#modelLabel"), fileInput: $("#fileInput"),
};

const store = {
  get(k, d) { try { const v = sessionStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } },
  set(k, v) { try { sessionStorage.setItem(k, JSON.stringify(v, (key, val) => (key.startsWith("_") ? undefined : val))); } catch { /* storage unavailable */ } },
  local(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } },
  setLocal(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage unavailable */ } },
};

const state = {
  meta: null,
  chats: store.get("upsf.chats2", []),
  route: { view: "home" },
  engine: store.local("upsf.engine", null),
  scope: { customer: null, period: null, horizon: null },
  streaming: null,
  recognizer: null,
  cache: {},
};

const PERIODS = [["last12", "Last 12 months"], ["last6", "Last 6 months"], ["last3", "Last 3 months"], ["ytd", "Year to date"], ["all", "All history"]];
const HORIZONS = [[1, "Next month"], [3, "Next 3 months"], [6, "Next 6 months"], [12, "Next 12 months"], [18, "Next 18 months"]];
const ENGINE_NAMES = { local: "Standard", ai: "Advanced", claude: "Advanced" }; // "claude": turns saved before the switch to OpenAI

const uid = () => (crypto.randomUUID?.() ?? `${Date.now()}${Math.random()}`).replace(/[-.]/g, "").slice(0, 20);
const chatById = (id) => state.chats.find((c) => c.id === id);
const currentChat = () => (state.route.view === "chat" ? chatById(state.route.id) : null);
const persist = () => store.set("upsf.chats2", state.chats.slice(0, 40));
const get = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error ?? `Request failed (${r.status})`); return r.json(); };
const cached = (key, url) => (state.cache[key] ??= get(url).catch((e) => { delete state.cache[key]; throw e; }));

// ---------------- boot ----------------
async function boot() {
  hydrateIcons();
  state.meta = await get("/api/meta");
  if (state.engine === "claude") state.engine = "ai"; // saved before the switch to OpenAI
  if (!state.engine || (state.engine === "ai" && !state.meta.engines.ai)) state.engine = state.meta.engines.ai ? "ai" : "local";
  applyMeta();
  setEngine(state.engine, false);
  updateSendButton();
  renderTopStrip();
  window.addEventListener("hashchange", route);
  route();
}

function applyMeta() {
  $("#vaultLine").textContent = `Encrypted · data to ${fmt.monthShort(state.meta.vault.to)}`;
}

// ---------------- routing ----------------
function go(hash) { if (location.hash === hash || (hash === "#/" && !location.hash)) route(); else location.hash = hash; }
function route() {
  const [view, id] = location.hash.replace(/^#\/?/, "").split("/");
  if (view === "q" && chatById(id)) state.route = { view: "chat", id };
  else if (["overview", "customers", "forecast", "pricing", "risk"].includes(view)) state.route = { view };
  else state.route = { view: "home" };
  if (state.streaming && !(state.route.view === "chat" && state.route.id === state.streaming.chatId)) stopStreaming();
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.nav === state.route.view));
  renderChatList();
  closeMobileSidebar();
  closePopover();
  els.page.className = "page";
  els.scroll.scrollTop = 0;
  const v = state.route.view;
  els.main.classList.toggle("is-empty", v === "home");
  if (v === "home") showStart();
  else if (v === "overview") showHome();
  else if (v === "customers") showCustomers();
  else if (v === "chat") showChat(state.route.id);
  else showReport(v);
}

function showStart() {
  setHead("", "");
  els.page.className = "page start";
  els.page.innerHTML = `<div class="hero"><h1>Where should we begin?</h1></div>`;
  els.input.focus();
}

function setHead(title, sub = "") {
  els.title.textContent = title;
  els.sub.textContent = sub;
  document.title = !title ? "UPS Future" : `${title} · UPS Future`;
}
const loading = () => { els.page.innerHTML = `<div class="loading">Loading…</div>`; };
const failed = (e) => { els.page.innerHTML = `<div class="notice">${icon("alert", "icon-sm")}<span>${esc(e.message || "Couldn't load this page.")}</span></div>`; };

// ---------------- pages ----------------
async function showHome() {
  if (state.route.view !== "overview") return;
  setHead("Overview", `Last 12 months · data through ${fmt.month(state.meta.vault.to)}`);
  loading();
  try {
    const h = await cached("home", "/api/home");
    if (state.route.view !== "overview") return;
    els.page.innerHTML = "";
    const stack = document.createElement("div");
    stack.className = "stack";
    stack.append(renderChart(h.stats), renderChart(h.revenue));
    const two = document.createElement("div");
    two.className = "grid-2";
    two.append(renderChart(h.top), renderChart(h.attention ?? { type: "list", title: "Needs attention", rows: [] }));
    stack.append(two);
    els.page.append(stack);
  } catch (e) { failed(e); }
}

const REPORTS = {
  forecast: { title: "Forecast", sub: "Revenue and pieces, next 12 months" },
  pricing: { title: "Pricing", sub: "Revenue per piece, and accounts billing below similar-size peers" },
  risk: { title: "Risk", sub: "Accounts with warning signs, as of the latest month" },
};
async function showReport(name) {
  const r = REPORTS[name];
  setHead(r.title, r.sub);
  loading();
  try {
    const out = await cached(`view:${name}`, `/api/view?name=${name}`);
    if (state.route.view !== name) return;
    els.page.innerHTML = "";
    const stack = document.createElement("div");
    stack.className = "stack";
    const sum = document.createElement("div");
    sum.className = "summary md";
    sum.innerHTML = markdown(out.narrative);
    const charts = out.charts.map(renderChart);
    if (out.charts[0]?.type === "stats") stack.append(charts.shift());
    stack.append(sum, ...charts);
    els.page.append(stack);
  } catch (e) { failed(e); }
}

const BANDS = ["All", "Top 10", "11–50", "51–200", "201+"];
const CUST_COLS = [
  { key: "name", label: "Account" },
  { key: "band", label: "Size", cls: "hide-sm" },
  { key: "revenue", label: "Revenue · 12 mo", num: true },
  { key: "yoy", label: "YoY", num: true },
  { key: "pieces", label: "Pieces", num: true, cls: "hide-sm" },
  { key: "yield", label: "Rev / piece", num: true },
  { key: "rateIndex", label: "vs. peers", num: true, cls: "hide-sm" },
  { key: "spark", label: "Last 12 months", cls: "hide-sm", nosort: true },
];
async function showCustomers() {
  const v = state.meta.vault;
  setHead("Customers", `${fmt.int(v.customers)} accounts${v.hasOther ? " plus long tail" : ""} · last 12 months`);
  loading();
  let rows;
  try { rows = await cached("customers", "/api/customers"); } catch (e) { failed(e); return; }
  if (state.route.view !== "customers") return;
  const ui = (state.custUI ??= { q: "", band: "All", sort: "revenue", dir: -1, limit: 100 });
  els.page.innerHTML = `
    <div class="toolbar">
      <input class="search" id="custQ" type="search" placeholder="Find an account, e.g. C-0042" value="${esc(ui.q)}" aria-label="Find an account">
      <div class="seg-text" role="group" aria-label="Size band">${BANDS.map((b) => `<button data-band="${esc(b)}" class="${ui.band === b ? "on" : ""}">${esc(b)}</button>`).join("")}</div>
      <span class="count" id="custCount"></span>
    </div>
    <div class="table-card"><table class="cust-table"><thead><tr>${CUST_COLS.map((c) => `<th class="${[c.num ? "num" : "", c.cls ?? "", c.nosort ? "" : "sortable"].join(" ").trim()}" data-key="${c.key}">${esc(c.label)}<span class="arr"></span></th>`).join("")}</tr></thead><tbody></tbody></table><div class="more-row" hidden><button class="btn" id="custMore"></button></div></div>`;
  const tbody = $("tbody", els.page);
  const fill = () => {
    const raw = ui.q.trim().toLowerCase();
    const digits = raw.replace(/^c(ustomer)?[\s-]*0*/, "");
    let list = rows.filter((r) => (ui.band === "All" || r.band === ui.band) && (!raw || r.name.toLowerCase().includes(raw) || (digits && r.name.toLowerCase().replace(/^c-?0*/, "").startsWith(digits))));
    list = [...list].sort((a, b) => {
      const x = a[ui.sort], y = b[ui.sort];
      if (x == null) return 1;
      if (y == null) return -1;
      return (typeof x === "string" ? x.localeCompare(y, "en", { numeric: true }) : x - y) * ui.dir;
    });
    $("#custCount").textContent = `${fmt.int(list.length)} account${list.length === 1 ? "" : "s"}`;
    tbody.innerHTML = list.slice(0, ui.limit).map((r) => `<tr data-name="${esc(r.name)}">
      <td class="acct">${esc(r.name)}</td>
      <td class="muted hide-sm">${esc(r.band ?? "")}</td>
      <td class="num">${fmt.money(r.revenue)}</td>
      <td class="num">${r.yoy == null ? `<span class="muted">new</span>` : `<span class="${r.yoy >= 0 ? "up" : "down"}">${fmt.pct(r.yoy)}</span>`}</td>
      <td class="num hide-sm">${fmt.compact(r.pieces)}</td>
      <td class="num">${fmt.rate(r.yield)}</td>
      <td class="num hide-sm">${r.rateIndex == null ? `<span class="muted">n/a</span>` : fmt.pct(r.rateIndex)}</td>
      <td class="hide-sm">${sparkline(r.spark)}</td></tr>`).join("") || `<tr><td colspan="8" class="muted">No accounts match.</td></tr>`;
    const more = $(".more-row", els.page);
    more.hidden = list.length <= ui.limit;
    $("#custMore").textContent = `Show all ${fmt.int(list.length)}`;
    $$("th.sortable", els.page).forEach((th) => { $(".arr", th).textContent = th.dataset.key === ui.sort ? (ui.dir < 0 ? "↓" : "↑") : ""; });
  };
  fill();
  $("#custQ").addEventListener("input", (e) => { ui.q = e.target.value; ui.limit = 100; fill(); });
  $$("[data-band]", els.page).forEach((b) => b.addEventListener("click", () => {
    ui.band = b.dataset.band;
    ui.limit = 100;
    $$("[data-band]", els.page).forEach((o) => o.classList.toggle("on", o === b));
    fill();
  }));
  $$("th.sortable", els.page).forEach((th) => th.addEventListener("click", () => {
    const k = th.dataset.key;
    ui.dir = ui.sort === k ? -ui.dir : k === "name" || k === "band" ? 1 : -1;
    ui.sort = k;
    fill();
  }));
  $("#custMore").addEventListener("click", () => { ui.limit = Infinity; fill(); });
  tbody.addEventListener("click", (e) => { const tr = e.target.closest("tr[data-name]"); if (tr) ask(`Tell me about ${tr.dataset.name}`, { fresh: true }); });
}

// ---------------- question threads ----------------
function showChat(id) {
  const chat = chatById(id);
  setHead("", "");
  els.page.className = "page narrow";
  els.page.innerHTML = "";
  chat.turns.forEach((t) => renderTurn(t, false));
  requestAnimationFrame(() => scrollToEnd(false));
}
const chatSub = (chat) => (chat.turns.length > 1 ? `${chat.turns.length} questions` : "");

function deleteChat(id) {
  fetch("/api/chat/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ chatId: id }) }).catch(() => {});
  state.chats = state.chats.filter((c) => c.id !== id);
  persist();
  if (state.route.view === "chat" && state.route.id === id) go("#/");
  else renderChatList();
}

function renderChatList() {
  const list = state.chats.filter((c) => c.turns.length);
  els.chatList.innerHTML = list.length ? "" : `<div class="sb-empty">None yet</div>`;
  list.forEach((c) => {
    const b = document.createElement("div");
    b.className = `chat-item${state.route.view === "chat" && c.id === state.route.id ? " active" : ""}`;
    b.setAttribute("role", "link");
    b.tabIndex = 0;
    b.title = c.title;
    b.innerHTML = `<span>${esc(c.title)}</span><button class="del" aria-label="Remove">${icon("x", "icon-sm")}</button>`;
    b.addEventListener("click", (e) => { if (e.target.closest(".del")) deleteChat(c.id); else go(`#/q/${c.id}`); });
    b.addEventListener("keydown", (e) => { if (e.key === "Enter") go(`#/q/${c.id}`); });
    els.chatList.appendChild(b);
  });
}

function renderTurn(t, live) {
  const el = document.createElement("article");
  el.className = "qa";
  el.innerHTML = `<div class="qa-q"></div>${t.scope ? `<div class="qa-scope">${esc(t.scope)}</div>` : ""}<div class="qa-body"><div class="notices"></div><div class="slot"></div><div class="md answer"></div><div class="charts"></div><div class="qa-meta" hidden></div></div>`;
  $(".qa-q", el).textContent = t.q;
  els.page.appendChild(el);
  t._el = el;
  updateTurn(t, live);
  return el;
}

function updateTurn(t, live) {
  const el = t._el;
  if (!el) return;
  $(".notices", el).innerHTML = (t.notices ?? []).map((n) => `<div class="notice">${icon("info", "icon-sm")}<span>${esc(n)}</span></div>`).join("");
  const slot = $(".slot", el);
  if (t.clarify) {
    if (!slot.querySelector(".clarify")) {
      slot.innerHTML = "";
      const box = document.createElement("div");
      box.className = `clarify${t.answered ? " answered" : ""}`;
      box.innerHTML = `<p>${esc(t.clarify.question)}</p><div class="opts"></div>`;
      t.clarify.options.forEach((o) => {
        const b = document.createElement("button");
        b.className = "opt-btn";
        b.textContent = o;
        b.addEventListener("click", () => { t.answered = true; box.classList.add("answered"); persist(); ask(o); });
        $(".opts", box).append(b);
      });
      slot.append(box);
    }
  } else if (live && !t.text && !t.charts.length) {
    if (!slot.firstChild) slot.innerHTML = `<div class="skeleton"><i></i><i></i><i></i></div>`;
  } else slot.innerHTML = "";
  $(".answer", el).innerHTML = markdown(t.text || "");
  const charts = $(".charts", el);
  while (charts.children.length < t.charts.length) charts.appendChild(renderChart(t.charts[charts.children.length]));
  const meta = $(".qa-meta", el);
  if (!live && (t.text || t.charts.length)) {
    meta.hidden = false;
    meta.innerHTML = `<button class="text-btn copy">${icon("copy", "icon-sm")}Copy</button><button class="text-btn rerun">${icon("refresh", "icon-sm")}Run again</button>${t.engine ? `<span class="sep">·</span><span>${ENGINE_NAMES[t.engine] ?? ""}${t.ms ? ` · ${(t.ms / 1000).toFixed(1)}s` : ""}</span>` : ""}`;
    $(".copy", meta).onclick = async (e) => {
      const btn = e.currentTarget;
      try { await navigator.clipboard.writeText(`${t.q}\n\n${t.text}`); btn.innerHTML = `${icon("check", "icon-sm")}Copied`; } catch { toast("Clipboard is blocked here"); }
    };
    $(".rerun", meta).onclick = () => ask(t.q);
  }
}

let raf = 0;
function scheduleUpdate(t) {
  if (raf) return;
  raf = requestAnimationFrame(() => { raf = 0; updateTurn(t, true); maybeStick(); });
}
let stick = true;
els.scroll.addEventListener("scroll", () => {
  const s = els.scroll;
  stick = s.scrollHeight - s.scrollTop - s.clientHeight < 140;
});
function maybeStick() { if (stick) scrollToEnd(false); }
function scrollToEnd(smooth = true) { els.scroll.scrollTo({ top: els.scroll.scrollHeight, behavior: smooth ? "smooth" : "auto" }); }

// ---------------- asking ----------------
function scopeSummary() {
  const s = state.scope;
  return [s.customer, s.period && (PERIODS.find((p) => p[0] === s.period)?.[1] ?? s.period), s.horizon && HORIZONS.find((h) => h[0] === s.horizon)?.[1]].filter(Boolean).join(" · ");
}

async function ask(text, { fresh = false } = {}) {
  text = text.trim();
  if (!text) return;
  if (state.streaming) stopStreaming();
  let chat = currentChat();
  if (!chat || fresh) {
    chat = { id: uid(), title: text.length > 60 ? `${text.slice(0, 58)}…` : text, turns: [], createdAt: Date.now() };
    state.chats.unshift(chat);
    persist();
    history.pushState(null, "", `#/q/${chat.id}`);
    route();
  }
  const t = { q: text, scope: scopeSummary() || null, text: "", charts: [], notices: [], clarify: null, engine: state.engine };
  chat.turns.push(t);
  
  renderTurn(t, true);
  renderChatList();
  els.input.value = "";
  autosize();
  stick = true;
  scrollToEnd();

  const controller = new AbortController();
  state.streaming = { controller, chatId: chat.id, turn: t };
  setStatus("Working");
  updateSendButton();
  const t0 = performance.now();
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chatId: chat.id, message: text, engine: state.engine, context: { customer: state.scope.customer, period: state.scope.period, horizon: state.scope.horizon } }),
      signal: controller.signal,
    });
    if (!res.ok || !res.body) throw new Error((await res.json().catch(() => ({}))).error ?? `Request failed (${res.status})`);
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value: chunk, done } = await reader.read();
      if (done) break;
      buf += dec.decode(chunk, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        const ev = raw.match(/^event: (.*)$/m)?.[1];
        const data = raw.match(/^data: (.*)$/m)?.[1];
        if (ev && data) onEvent(t, ev, JSON.parse(data));
      }
    }
  } catch (err) {
    if (err.name !== "AbortError") t.text += `${t.text ? "\n\n" : ""}_${err.message || "Connection lost."}_`;
  } finally {
    cancelAnimationFrame(raf);
    raf = 0;
    t.ms = t.ms ?? Math.round(performance.now() - t0);
    if (state.streaming?.turn === t) state.streaming = null;
    setStatus(null);
    updateTurn(t, false);
    updateSendButton();
    persist();
    maybeStick();
  }
}

function onEvent(t, ev, data) {
  switch (ev) {
    case "engine": t.engine = data.engine; break;
    case "status": setStatus(data.label); break;
    case "tool": if (data.state === "running") setStatus(data.label); break;
    case "chart": t.charts.push(data); break;
    case "text": t.text += data.delta; break;
    case "clarify": t.clarify = data; break;
    case "notice": t.notices.push(data.text); break;
    case "error": t.text += `${t.text ? "\n\n" : ""}_${data.message}_`; break;
    case "done": t.ms = data.ms; t.engine = data.engine; break;
  }
  scheduleUpdate(t);
}

function stopStreaming() {
  if (!state.streaming) return;
  state.streaming.controller.abort();
  state.streaming = null;
  setStatus(null);
  updateSendButton();
}

function setStatus(label) {
  if (!label) { els.statusStrip.hidden = true; return; }
  els.statusStrip.hidden = false;
  els.statusText.textContent = `${label}…`;
}

document.addEventListener("ask", (e) => ask(e.detail.text, { fresh: state.route.view !== "chat" }));

// ---------------- composer ----------------
function autosize() {
  const t = els.input;
  t.style.height = "auto";
  t.style.height = `${Math.min(200, Math.max(26, t.scrollHeight))}px`;
  updateSendButton();
}

function updateSendButton() {
  const b = els.send;
  if (state.streaming) { b.innerHTML = icon("stop"); b.setAttribute("aria-label", "Stop"); b.title = "Stop"; }
  else if (els.input.value.trim()) { b.innerHTML = icon("arrowUp"); b.setAttribute("aria-label", "Send"); b.title = "Send"; }
  else { b.innerHTML = icon("wave"); b.setAttribute("aria-label", "Voice input"); b.title = "Dictate"; }
}

els.input.addEventListener("input", autosize);
els.input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (els.input.value.trim()) ask(els.input.value); }
});
els.composer.addEventListener("submit", (e) => {
  e.preventDefault();
  if (state.streaming) { stopStreaming(); return; }
  if (els.input.value.trim()) ask(els.input.value);
  else dictate();
});

function dictate() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { toast("Voice input isn't available in this browser"); els.input.focus(); return; }
  if (state.recognizer) { state.recognizer.stop(); return; }
  const r = new SR();
  r.lang = navigator.language || "en-US";
  r.interimResults = true;
  const base = els.input.value;
  r.onresult = (e) => { els.input.value = base + [...e.results].map((x) => x[0].transcript).join(""); autosize(); };
  r.onend = () => { state.recognizer = null; els.send.classList.remove("listening"); updateSendButton(); };
  r.onerror = () => toast("Couldn't hear that. Check microphone access.");
  state.recognizer = r;
  els.send.classList.add("listening");
  r.start();
}

// ---------------- engine ----------------
function setEngine(engine, save = true) {
  if (engine === "ai" && !state.meta.engines.ai) engine = "local";
  state.engine = engine;
  if (save) store.setLocal("upsf.engine", engine);
  els.modelLabel.textContent = ENGINE_NAMES[engine];
}

// ---------------- scope strip ----------------
function renderTopStrip() {
  const s = state.scope;
  const strip = els.topStrip;
  const tags = [];
  if (s.customer) tags.push(["customer", s.customer]);
  if (s.period) tags.push(["period", PERIODS.find((p) => p[0] === s.period)?.[1] ?? s.period]);
  if (s.horizon) tags.push(["horizon", HORIZONS.find((h) => h[0] === s.horizon)?.[1]]);
  $$(".seg button").forEach((b) => b.classList.toggle("on", Boolean(s[b.dataset.pop])));
  if (!tags.length) { strip.hidden = true; return; }
  strip.hidden = false;
  strip.innerHTML = `<div class="grow"><span>Focus</span>${tags.map(([k, v]) => `<span class="scope-tag">${esc(v)}<button data-clear="${k}" aria-label="Remove ${esc(v)}">${icon("x", "icon-sm")}</button></span>`).join("")}</div><button class="strip-btn" data-clear="all">Clear</button>`;
  $$("[data-clear]", strip).forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.clear === "all") state.scope = { customer: null, period: null, horizon: null };
    else state.scope[b.dataset.clear] = null;
    renderTopStrip();
  }));
}

// ---------------- popovers ----------------
function openPopover(anchor, build) {
  const pop = els.popover;
  const key = anchor.id + (anchor.dataset.pop ?? "");
  if (!pop.hidden && pop.dataset.anchor === key) { closePopover(); return; }
  pop.innerHTML = "";
  build(pop);
  pop.hidden = false;
  pop.dataset.anchor = key;
  const r = anchor.getBoundingClientRect();
  const pr = pop.getBoundingClientRect();
  const left = Math.min(r.left, window.innerWidth - pr.width - 12);
  let top = r.top - pr.height - 10;
  if (top < 10) top = r.bottom + 10;
  pop.style.left = `${Math.max(12, left)}px`;
  pop.style.top = `${top}px`;
  pop.querySelector("input")?.focus();
}
function closePopover() { els.popover.hidden = true; els.popover.dataset.anchor = ""; }
document.addEventListener("mousedown", (e) => {
  if (!els.popover.hidden && !els.popover.contains(e.target) && !e.target.closest("[data-pop], #modelChip")) closePopover();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { closePopover(); closeModal(); }
  if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "o") { e.preventDefault(); go("#/"); els.input.focus(); }
});

function option({ title, sub, selected, disabled, onPick }) {
  const b = document.createElement("button");
  b.className = `opt${selected ? " sel" : ""}`;
  b.disabled = Boolean(disabled);
  b.innerHTML = `<span class="txt">${esc(title)}${sub ? `<small>${esc(sub)}</small>` : ""}</span>${icon("check", "check")}`;
  b.addEventListener("click", () => { onPick(); closePopover(); });
  return b;
}

els.modelChip.addEventListener("click", () => openPopover(els.modelChip, (pop) => {
  const ai = state.meta.engines.ai;
  pop.insertAdjacentHTML("beforeend", `<div class="pop-title">Analysis</div>`);
  pop.append(
    option({ title: "Standard", sub: "Instant. Runs on this computer; nothing leaves it.", selected: state.engine === "local", onPick: () => setEngine("local") }),
    option({ title: "Advanced", sub: ai ? `${state.meta.model.label} reads the same analyses and writes a fuller answer.` : "Needs an OpenAI API key in .env", selected: state.engine === "ai", disabled: !ai, onPick: () => setEngine("ai") }),
  );
}));

$$(".seg button").forEach((btn) => btn.addEventListener("click", () => {
  const kind = btn.dataset.pop;
  openPopover(btn, (pop) => {
    if (kind === "customer") {
      pop.insertAdjacentHTML("beforeend", `<div class="pop-title">Account</div><input class="pop-search" placeholder="Search, e.g. C-0042" aria-label="Search accounts"><div class="pop-list"></div>`);
      const list = $(".pop-list", pop);
      const fill = (q = "") => {
        list.innerHTML = "";
        list.append(option({ title: "All accounts", sub: "Whole portfolio", selected: !state.scope.customer, onPick: () => { state.scope.customer = null; renderTopStrip(); } }));
        const needle = q.trim().toLowerCase();
        const digits = needle.replace(/^c-?0*/, "");
        state.meta.customers
          .filter((c) => !needle || c.name.toLowerCase().includes(needle) || (digits && c.name.toLowerCase().replace(/^c-?0*/, "").startsWith(digits)))
          .sort((a, b) => (a.rank ?? 1e9) - (b.rank ?? 1e9))
          .slice(0, 60)
          .forEach((c) => list.append(option({ title: c.name, sub: c.rank ? `#${c.rank} by revenue · ${c.band}` : c.band, selected: state.scope.customer === c.name, onPick: () => { state.scope.customer = c.name; renderTopStrip(); els.input.focus(); } })));
      };
      fill();
      $(".pop-search", pop).addEventListener("input", (e) => fill(e.target.value));
      $(".pop-search", pop).addEventListener("keydown", (e) => { if (e.key === "Enter") list.querySelectorAll(".opt")[1]?.click(); });
    } else if (kind === "period") {
      pop.insertAdjacentHTML("beforeend", `<div class="pop-title">Period</div>`);
      [...PERIODS, ...yearOptions()].forEach(([k, label]) => pop.append(option({ title: label, selected: state.scope.period === k, onPick: () => { state.scope.period = state.scope.period === k ? null : k; renderTopStrip(); els.input.focus(); } })));
    } else {
      pop.insertAdjacentHTML("beforeend", `<div class="pop-title">Forecast horizon</div>`);
      HORIZONS.forEach(([k, label]) => pop.append(option({ title: label, selected: state.scope.horizon === k, onPick: () => { state.scope.horizon = state.scope.horizon === k ? null : k; renderTopStrip(); els.input.focus(); } })));
    }
  });
}));

function yearOptions() {
  const from = Number(state.meta.vault.from.slice(0, 4)), to = Number(state.meta.vault.to.slice(0, 4));
  const out = [];
  for (let y = to; y >= from; y--) out.push([String(y), String(y)]);
  return out;
}

// ---------------- modal ----------------
function openModal(html, after) {
  els.sheet.innerHTML = html;
  els.modal.hidden = false;
  $$("[data-close]", els.sheet).forEach((b) => b.addEventListener("click", closeModal));
  after?.(els.sheet);
}
function closeModal() { els.modal.hidden = true; els.sheet.innerHTML = ""; }
els.modal.addEventListener("mousedown", (e) => { if (e.target === els.modal) closeModal(); });

function openVault() {
  const v = state.meta.vault;
  const ai = state.meta.engines.ai;
  openModal(`
    <div class="sheet-head"><h2>Data vault</h2><button class="icon-btn" data-close aria-label="Close">${icon("x")}</button></div>
    <div class="sheet-body">
      <div class="kv">
        <div class="k">Contents</div><div class="v">${fmt.int(v.customers)} accounts${v.hasOther ? " plus long tail" : ""} · ${v.services.length} service levels · ${esc(fmt.month(v.from))} – ${esc(fmt.month(v.to))}</div>
        <div class="k">Rows</div><div class="v">${fmt.int(v.records)}</div>
        <div class="k">Encryption</div><div class="v">${esc(v.cipher.toUpperCase())}, key derived with ${esc(v.kdf)}</div>
        <div class="k">Fingerprint</div><div class="v">${esc(v.fingerprint)}</div>
        <div class="k">Sealed</div><div class="v">${esc(new Date(v.sealedAt).toLocaleString())}</div>
        ${v.invoiceWeekday ? `<div class="k">Invoice day</div><div class="v">${esc(v.invoiceWeekday)} (detected from the data)</div>` : ""}
        <div class="k">Server</div><div class="v">${esc(v.binding)}, this computer only</div>
      </div>
      <h3>What leaves this computer</h3>
      <ul class="checklist">
        <li>${icon("check", "icon-sm")}<span><b>Standard:</b> nothing. Every number is calculated locally.</span></li>
        <li>${icon("check", "icon-sm")}<span><b>Advanced:</b> your question and the calculated summaries (totals, growth, forecasts), never the rows. ${v.pseudonymised ? "Accounts are already coded (C-0001…), so there are no real names to send." : v.privacy ? "Customer names are replaced with aliases before sending." : "Name masking is off."}</span></li>
        <li>${icon("check", "icon-sm")}<span>Your questions stay in this browser tab and clear when it closes. The audit log records which analyses ran, not what you asked.</span></li>
      </ul>
      ${ai ? "" : `<h3>Turn on Advanced</h3><p class="help">Add an OpenAI API key to <code>.env</code> in the project folder, then restart the server.</p><div class="mono">OPENAI_API_KEY=sk-…</div>`}
      <h3>Replace the data</h3>
      <p class="help">Import a CSV. It is read, encrypted into the vault (the previous vault is kept as a backup) and not stored anywhere else.</p>
      <div class="mono">month,customer,service_level,pieces,revenue
2026-09-01,C-0001,1,1843,61250.40</div>
      <div class="btn-row"><button class="btn" data-close>Close</button><button class="btn primary" id="importBtn">${icon("upload", "icon-sm")}Import CSV…</button></div>
    </div>`, (sheet) => {
    $("#importBtn", sheet).addEventListener("click", () => els.fileInput.click());
  });
}

els.fileInput.addEventListener("change", async () => {
  const file = els.fileInput.files[0];
  els.fileInput.value = "";
  if (!file) return;
  if (!confirm(`Replace the vault's data with "${file.name}" (${(file.size / 1024 / 1024).toFixed(1)} MB)? The current vault is kept as a backup.`)) return;
  toast("Encrypting into the vault…");
  try {
    const res = await fetch("/api/vault/import", { method: "POST", headers: { "Content-Type": "text/csv" }, body: await file.text() });
    const out = await res.json();
    if (!res.ok) throw new Error(out.error);
    state.meta = out.meta;
    state.cache = {};
    applyMeta();
    closeModal();
    route();
    toast(`Imported ${fmt.int(out.summary.rows)} rows · ${fmt.int(out.summary.customers)} accounts`);
  } catch (e) {
    toast(e.message || "Import failed");
  }
});
$("#attachBtn").addEventListener("click", openVault);

// ---------------- sidebar ----------------
$$("[data-nav]").forEach((b) => b.addEventListener("click", () => go(b.dataset.nav === "home" ? "#/" : `#/${b.dataset.nav}`)));
$$("[data-action='vault']").forEach((b) => b.addEventListener("click", openVault));
$("#newChatBtn").addEventListener("click", () => { go("#/"); els.input.focus(); });
$("#collapseBtn").addEventListener("click", () => {
  if (window.innerWidth <= 860) closeMobileSidebar(); else els.app.classList.add("collapsed");
});
$("#openSidebarBtn").addEventListener("click", () => {
  if (window.innerWidth <= 860) els.app.classList.add("mobile-open"); else els.app.classList.remove("collapsed");
});
function closeMobileSidebar() { els.app.classList.remove("mobile-open"); }

let toastTimer;
function toast(text) {
  document.querySelector(".toast")?.remove();
  const t = document.createElement("div");
  t.className = "toast";
  t.textContent = text;
  document.body.appendChild(t);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.remove(), 2600);
}

boot().catch((e) => {
  els.page.innerHTML = `<div class="notice">${icon("alert", "icon-sm")}<span>Couldn't reach the UPS Future server: ${esc(e.message)}</span></div>`;
});
