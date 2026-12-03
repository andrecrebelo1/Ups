// UPS Future server. Binds to localhost only, serves the UI, and streams answers over SSE.
// There is deliberately no endpoint that returns raw rows — only analysed aggregates leave the vault.
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import OpenAI from "openai";
import { Analyst } from "./lib/engine.js";
import { aiAvailable, MODEL, MODEL_LABEL, runAI } from "./lib/ai.js";
import { runLocal } from "./lib/local.js";
import { Privacy } from "./lib/privacy.js";
import { datasetFromCSV } from "./lib/importer.js";
import { readVault, writeVault } from "./lib/vault.js";

const root = path.dirname(fileURLToPath(import.meta.url));
const PUBLIC = path.join(root, "public");
const VAULT_FILE = path.join(root, "vault", "volume.vault");
const AUDIT_FILE = path.join(root, "vault", "audit.log");
const RADAR_FILE = path.join(root, "vault", "radar.vault");
const HOST = "127.0.0.1";
const PORT = Number(process.env.PORT || 4317);
const PRIVACY = (process.env.PRIVACY_MODE ?? "on") !== "off";

if (!process.env.VAULT_PASSPHRASE || !fs.existsSync(VAULT_FILE)) {
  console.error("No vault yet. Run `npm run seed` (demo data) or `npm run import -- your.csv` first.");
  process.exit(1);
}

let analyst, privacy, vaultInfo, homeCache;
function loadVault() {
  const { dataset, info } = readVault(VAULT_FILE, process.env.VAULT_PASSPHRASE);
  analyst = new Analyst(dataset, info);
  if (fs.existsSync(RADAR_FILE)) {
    try {
      const r = analyst.attachRadar(readVault(RADAR_FILE, process.env.VAULT_PASSPHRASE).dataset);
      console.log(r.ok ? "Forecast model: Radar v3 (vault/radar.vault)" : `Radar v3 not used (${r.why}); forecasting with Holt-Winters.`);
    } catch (e) { console.error(`Radar v3 not loaded: ${e.message}`); }
  } else console.log("Forecast model: Holt-Winters (run npm run radar to use Radar v3).");
  // Pseudonymised data (C-0001…) has nothing to mask; real names are masked before anything reaches OpenAI.
  privacy = new Privacy(analyst.customers, PRIVACY && !analyst.pseudonymised);
  homeCache = null;
  vaultInfo = { ...info, source: dataset.source };
}
loadVault();

// Per-chat state lives in memory only (cleared on restart).
const chats = new Map();
function chatState(id) {
  if (!chats.has(id)) {
    if (chats.size > 300) chats.delete(chats.keys().next().value);
    chats.set(id, { history: [], last: null, busy: false });
  }
  return chats.get(id);
}

function audit(event) {
  fs.appendFile(AUDIT_FILE, JSON.stringify({ ts: new Date().toISOString(), ...event }) + "\n", { mode: 0o600 }, () => {});
}

const SECURITY_HEADERS = {
  "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; style-src-attr 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'; media-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
  "Cross-Origin-Opener-Policy": "same-origin",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
};
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2" };

function send(res, status, body, type = "application/json; charset=utf-8") {
  res.writeHead(status, { ...SECURITY_HEADERS, "Content-Type": type, "Cache-Control": "no-store" });
  res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}

function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on("data", (c) => {
      size += c.length;
      if (size > limit) { reject(Object.assign(new Error("Request too large"), { status: 413 })); req.destroy(); return; }
      chunks.push(c);
    });
    req.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    req.on("error", reject);
  });
}

function meta() {
  const cov = analyst.coverage();
  return {
    engines: { ai: aiAvailable(), local: true },
    model: { id: MODEL, label: MODEL_LABEL },
    vault: {
      ...vaultInfo,
      records: cov.records,
      customers: cov.accounts,
      hasOther: cov.hasOther,
      months: cov.months,
      from: cov.from,
      to: cov.to,
      services: cov.services,
      invoiceWeekday: cov.invoiceWeekday,
      pseudonymised: analyst.pseudonymised,
      forecastModel: analyst.radar ? "Radar v3 (LightGBM)" : "Holt-Winters ensemble",
      privacy: privacy.enabled,
      binding: `${HOST}:${PORT}`,
    },
    customers: analyst.customers.map((c) => ({ name: c.name, rank: c.rank ?? null, band: c.band })),
  };
}

async function handleChat(req, res) {
  const body = JSON.parse(await readBody(req, 64 * 1024) || "{}");
  const chatId = String(body.chatId || "").slice(0, 64);
  const text = String(body.message || "").trim().slice(0, 4000);
  if (!chatId || !text) return send(res, 400, { error: "chatId and message are required" });
  const ctx = {
    customer: body.context?.customer ? analyst.findCustomer(body.context.customer)?.name : undefined,
    period: typeof body.context?.period === "string" ? body.context.period : undefined,
    horizon: Number.isInteger(body.context?.horizon) ? body.context.horizon : undefined,
  };
  const state = chatState(chatId);
  if (state.busy) return send(res, 409, { error: "This chat is still answering." });
  state.busy = true;

  res.writeHead(200, { ...SECURITY_HEADERS, "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store", Connection: "keep-alive", "X-Accel-Buffering": "no" });
  const controller = new AbortController();
  res.on("close", () => controller.abort());
  const emit = (event, data) => { if (!res.writableEnded) res.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`); };
  const tools = [];
  const t0 = Date.now();
  let engine = (body.engine === "ai" || body.engine === "claude") && aiAvailable() ? "ai" : "local";
  emit("engine", { engine });

  const scopeNote = [ctx.customer && `customer: ${ctx.customer}`, ctx.period && `period: ${ctx.period}`, ctx.horizon && `forecast horizon: ${ctx.horizon} months`].filter(Boolean).join("; ");
  try {
    if (engine === "ai") {
      const before = state.history.length;
      try {
        await runAI({
          history: state.history,
          userText: scopeNote ? `${text}\n\n(Scope selected in the composer — ${scopeNote}.)` : text,
          analyst, privacy, emit, signal: controller.signal, audit: (t) => tools.push(t),
        });
      } catch (err) {
        state.history.length = before; // keep the conversation well-formed
        if (controller.signal.aborted) throw err;
        const why = err instanceof OpenAI.AuthenticationError ? "OpenAI rejected the API key"
          : err instanceof OpenAI.RateLimitError ? "OpenAI is rate-limited or out of credit right now"
          : err instanceof OpenAI.APIConnectionError ? "OpenAI couldn't be reached"
          : err instanceof OpenAI.APIError ? `OpenAI returned an error (${err.status})` : "OpenAI failed";
        console.error("[openai]", err?.message ?? err);
        emit("notice", { text: `${why} — answered with the Standard engine instead.` });
        engine = "local";
        state.last = await runLocal({ text, ctx, analyst, emit, last: state.last, signal: controller.signal, audit: (t) => tools.push(t) });
      }
    } else {
      state.last = await runLocal({ text, ctx, analyst, emit, last: state.last, signal: controller.signal, audit: (t) => tools.push(t) });
    }
    emit("done", { ms: Date.now() - t0, engine });
  } catch (err) {
    if (!controller.signal.aborted) {
      console.error(err);
      emit("error", { message: "Something went wrong while answering. Please try again." });
    }
  } finally {
    state.busy = false;
    audit({ type: "query", chat: crypto.createHash("sha256").update(chatId).digest("hex").slice(0, 12), engine, tools, ms: Date.now() - t0, chars: text.length });
    res.end();
  }
}

async function handleImport(req, res) {
  const csv = await readBody(req, 64 * 1024 * 1024);
  let parsed;
  try {
    parsed = datasetFromCSV(csv);
  } catch (e) {
    return send(res, 400, { error: e.message });
  }
  writeVault(VAULT_FILE, parsed.dataset, process.env.VAULT_PASSPHRASE);
  loadVault();
  chats.clear();
  audit({ type: "import", ...parsed.summary, services: parsed.summary.services.length, fingerprint: vaultInfo.fingerprint });
  send(res, 200, { ok: true, summary: parsed.summary, meta: meta() });
}

function serveStatic(req, res) {
  const url = new URL(req.url, "http://localhost");
  let rel = decodeURIComponent(url.pathname);
  if (rel === "/") rel = "/index.html";
  const file = path.resolve(PUBLIC, "." + rel);
  if (!file.startsWith(PUBLIC + path.sep)) return send(res, 403, { error: "Forbidden" });
  fs.readFile(file, (err, buf) => {
    if (err) return send(res, 404, "Not found", "text/plain; charset=utf-8");
    res.writeHead(200, { ...SECURITY_HEADERS, "Content-Type": TYPES[path.extname(file)] ?? "application/octet-stream", "Cache-Control": "no-cache" });
    res.end(buf);
  });
}

const ALLOWED_HOSTS = new Set([`127.0.0.1:${PORT}`, `localhost:${PORT}`, `[::1]:${PORT}`]);

const server = http.createServer(async (req, res) => {
  // DNS-rebinding guard: only answer requests addressed to this machine.
  if (!ALLOWED_HOSTS.has(req.headers.host ?? "")) return send(res, 421, { error: "Misdirected request" });
  const url = new URL(req.url, "http://localhost");
  try {
    if (url.pathname.startsWith("/api/")) {
      if (req.method === "POST") {
        const origin = req.headers.origin;
        if (origin && !ALLOWED_HOSTS.has(origin.replace(/^https?:\/\//, ""))) return send(res, 403, { error: "Cross-origin request blocked" });
      }
      if (req.method === "GET" && url.pathname === "/api/meta") return send(res, 200, meta());
      if (req.method === "GET" && url.pathname === "/api/customers") return send(res, 200, analyst.customersTable());
      if (req.method === "GET" && url.pathname === "/api/home") return send(res, 200, (homeCache ??= analyst.home()));
      if (req.method === "GET" && url.pathname === "/api/view") {
        const v = url.searchParams.get("name");
        const views = { forecast: () => analyst.forecast({ horizon: 12 }), pricing: () => analyst.pricing({}), risk: () => analyst.risk_scan({}), overview: () => analyst.overview({}) };
        if (!views[v]) return send(res, 404, { error: "Unknown view" });
        const out = views[v]();
        return send(res, 200, { title: out.title, charts: out.charts, narrative: out.narrative });
      }
      if (req.method === "POST" && url.pathname === "/api/chat") return await handleChat(req, res);
      if (req.method === "POST" && url.pathname === "/api/chat/reset") {
        const { chatId } = JSON.parse((await readBody(req, 4096)) || "{}");
        chats.delete(String(chatId));
        return send(res, 200, { ok: true });
      }
      if (req.method === "POST" && url.pathname === "/api/vault/import") return await handleImport(req, res);
      return send(res, 404, { error: "Not found" });
    }
    if (req.method !== "GET" && req.method !== "HEAD") return send(res, 405, { error: "Method not allowed" });
    serveStatic(req, res);
  } catch (err) {
    console.error(err);
    if (!res.headersSent) send(res, err.status ?? 500, { error: err.status ? err.message : "Internal error" });
  }
});

server.listen(PORT, HOST, () => {
  const m = meta();
  console.log(`\n  UPS Future  →  http://localhost:${PORT}`);
  console.log(`  Vault       ${m.vault.records.toLocaleString("en-US")} rows · ${m.vault.customers} accounts · ${m.vault.from} → ${m.vault.to} · ${m.vault.cipher} · #${m.vault.fingerprint}`);
  console.log(`  Engine      ${m.engines.ai ? `Advanced (${MODEL_LABEL}${analyst.pseudonymised ? "" : `, names ${privacy.enabled ? "masked" : "NOT masked"}`}) + Standard fallback` : "Standard (set OPENAI_API_KEY in .env to enable Advanced)"}\n`);
});
