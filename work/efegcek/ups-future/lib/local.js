// Standard engine: answers without any network call. A small intent parser maps the question
// onto the same analyst tools the AI model uses, and asks a short question back when the request is
// too vague, refers to something that isn't in the data, or could mean several things.
import { runTool } from "./engine.js";
import { nextLabels } from "./forecast.js";
import * as f from "./format.js";
import { TOOL_LABELS } from "./ai.js";

const has = (t, re) => re.test(t);
const MONTH_NUM = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
const KNOWN_CAPS = /^(UPS|I|YoY|MoM|YTD|Q[1-4]|Level|Levels|OTHER|Other|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|January|February|March|April|June|July|August|September|October|November|December|Monday|Tuesday|Wednesday|Thursday|Friday|What|Which|Who|How|Why|When|Show|Tell|Give|Compare|List|Forecast|Predict|Is|Are|Can|Could|Should|Do|Does|And|Or|The|Our|My|Top|Next|Last|This|Please|Rank|Break|Find|Revenue|Pieces|Volume|Service|Services|Rate|Rates|Pricing|Price|Account|Accounts|Customer|Customers|Growth|Risk|Seasonality|Season|Portfolio|Overview|Summary|Trend|Total|Peak|Holiday|Christmas|Thanksgiving|Black|Friday|Cyber|Easter|New|Year|Quarter|Month|Week|Ground|Air|Express|Standard|Saver|Overnight)$/;

function parseScope(text, ctx, analyst) {
  const t = ` ${text.toLowerCase()} `;
  const mentioned = analyst.mentionedCustomers(text).map((c) => c.name);
  const sm = text.match(/\b(?:service\s*level|level|svc|sl)\s*([0-9]+)\b/i);
  const service = sm && analyst.findService(sm[1]) != null ? analyst.services[analyst.findService(sm[1])] : analyst.services.find((s) => !/^Level \d+$/.test(s) && t.includes(s.toLowerCase()));

  // Months from the last month of data to a named future month, quarter or year ("Q1 2027", "december", "2027").
  const lastLabel = analyst.labels[analyst.nM - 1];
  const ly = Number(lastLabel.slice(0, 4)), lm = Number(lastLabel.slice(5, 7));
  const ahead = (y, m) => (y - ly) * 12 + (m - lm);
  const years = [...t.matchAll(/\b(20\d\d)\b/g)].map((m) => Number(m[1]));
  const yr = (s) => (s ? (s.length === 2 ? 2000 + Number(s) : Number(s)) : null);
  let target = null;
  let qm = t.match(/\bq([1-4])\b(?:\s*(?:of\s*)?'?(20\d\d|\d\d)\b)?/);
  if (!qm) { const r = t.match(/\b(20\d\d)\s*q([1-4])\b/); if (r) qm = [r[0], r[2], r[1]]; }
  let mm = t.match(/\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b(?:\s+(20\d\d))?/);
  if (mm && mm[1] === "may" && !mm[2] && !/\b(in|for|of|by|through|thru|until|to|next) may\b/.test(t)) mm = null; // "may I see…"
  const futureWords = /fore?c[ae]?a?s?t|predict|project|outlook|expect|\bwill\b|going to|\bnext\b|upcoming|coming|ahead|budget|plan/.test(t);
  if (!futureWords && !years.some((y) => y > ly)) qm = mm = null;
  if (qm) { const q = Number(qm[1]), y = yr(qm[2]) ?? years[0] ?? (q * 3 > lm ? ly : ly + 1); target = ahead(y, q * 3); }
  else if (mm) { const m = MONTH_NUM[mm[1].slice(0, 3)], y = yr(mm[2]) ?? years[0] ?? (m > lm ? ly : ly + 1); target = ahead(y, m); }
  else if (years.some((y) => y > ly)) target = ahead(Math.max(...years), 12);

  let horizon;
  const hm = t.match(/(\d{1,2})\s*(?:-|\s)?(months?|mos?|quarters?)\b/);
  if (hm && has(t, /next|forecast|predict|coming|ahead|outlook/)) horizon = /quarter/.test(hm[2]) ? Number(hm[1]) * 3 : Number(hm[1]);
  else if (has(t, /next (year|12 months)|full year/)) horizon = 12;
  else if (has(t, /next quarter/)) horizon = 3;
  else if (has(t, /next month/)) horizon = 1;
  else if (target > 0 && target <= 18) horizon = target;
  else if (has(t, /peak season|holiday|christmas/)) horizon = 3;
  const tooFar = target > 18 && !horizon;

  let period;
  if (has(t, /\bytd\b|year.to.date|this year/)) period = "ytd";
  else if (has(t, /all (time|history)|3 years|three years|since 2024|ever\b/)) period = "all";
  else if (has(t, /last (6|six) months/)) period = "last6";
  else if (has(t, /last (3|three) months|last quarter/)) period = "last3";
  else if (has(t, /last (12|twelve) months/)) period = "last12";
  else if (has(t, /\b(?:how (?:did|was)|in|for|during) last year\b/) && analyst.labels.some((l) => l.startsWith(String(ly - 1)))) period = String(ly - 1);
  else { const y = t.match(/\b(20\d\d)\b/); if (y && analyst.labels.some((l) => l.startsWith(y[1]))) period = y[1]; }
  // A past year the data doesn't cover (e.g. 2019): worth asking back rather than silently showing something else.
  const missingYear = years.find((y) => y <= ly && !analyst.labels.some((l) => l.startsWith(String(y))));

  const usedScope = Boolean(mentioned.length || service || period || horizon);
  return {
    t, mentioned, service, horizon, period, usedScope, target, tooFar, missingYear, years,
    customer: mentioned[0] ?? ctx.customer ?? undefined,
    horizonOrCtx: horizon ?? ctx.horizon, periodOrCtx: period ?? ctx.period,
  };
}

const strip = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v != null && v !== ""));
// Inputs each tool accepts, so a follow-up only carries over what the tool can use.
const FIELDS = { overview: ["period"], rank_customers: ["by", "period", "service", "limit"], customer_profile: ["customer"], forecast: ["customer", "service", "horizon", "metric"], compare_customers: ["customers", "period"], seasonality: ["customer", "service", "metric"], breakdown: ["dimension", "period"], risk_scan: ["limit"], pricing: ["service", "period", "limit"] };
const pick = (tool, input = {}) => strip(Object.fromEntries((FIELDS[tool] ?? []).map((k) => [k, input[k]])));

/** Returns { tool, input } or { clarify: { question, options[] } }. */
export function planLocal(text, ctx = {}, analyst, last = null) {
  const s = parseScope(text, ctx, analyst);
  const { t, mentioned, service } = s;
  const period = s.periodOrCtx, horizon = s.horizonOrCtx, customer = s.customer;
  const top = analyst.accounts.filter((c) => c.rank <= 3).sort((a, b) => a.rank - b.rank).map((c) => c.name);
  const words = t.trim().split(/\s+/).filter(Boolean);
  // "forecast it", "and the seasonality?" right after an account answer: keep talking about that account.
  const carried = customer ?? (last?.input?.customer && has(t, /^\s*(and|what about|how about|also|now)|(it|its|they|them|their|this (account|customer|one)|that (account|customer|one))/) ? last.input.customer : undefined);

  // --- things worth asking back about ---
  if (!t.trim() || words.length === 1 && has(t, /^\s*(hi|hey|hello|help|\?+|test|yo|start)\s*$/)) {
    return { clarify: { question: "What would you like to look at?", options: ["How is revenue trending?", "Forecast the next 6 months", "Which accounts need attention?", "Where are we underpricing?"] } };
  }
  const unknown = analyst.unknownCodes(text);
  if (unknown.length) {
    return { clarify: { question: `I can't find ${unknown[0]}. Accounts run from ${analyst.firstCode} to ${analyst.lastCode}. Which one did you mean?`, options: [...top.map((n) => `Tell me about ${n}`), "Show the largest accounts"] } };
  }
  if (analyst.pseudonymised && !mentioned.length) {
    const proper = [...text.matchAll(/(?:[^.?!\s]\s)([A-Z][a-zA-Z&'’.-]{2,}(?:\s[A-Z][a-zA-Z&'’.-]+)*)/g)].map((m) => m[1]).filter((w) => !w.split(/\s/).every((x) => KNOWN_CAPS.test(x)));
    if (proper.length && has(t, /\b(how|tell|about|for|is|doing|compare|forecast|show)\b/)) {
      return { clarify: { question: `Customers are anonymised in this data, so I can't look up “${proper[0]}” by name. Which account code is it?`, options: [...top.map((n) => `Tell me about ${n}`), "Show the largest accounts"] } };
    }
  }
  if (has(t, /\b(profit|margin|cost|costs|ebit|p&l|contribution)\b/)) {
    return { clarify: { question: "The data has revenue and pieces, but no costs, so I can't work out profit or margin. Would one of these help instead?", options: ["Where are we underpricing?", "Revenue per piece by service level", "What drove revenue change this year?"] } };
  }
  if (has(t, /\b(region|regions|state|states|city|zone|zones|country|industry|industries|sector|vertical|weight|lbs|kg|zip|lane|lanes|daily|per day|weekday)\b/) && !has(t, /\bby (service|size)\b/)) {
    return { clarify: { question: "That level of detail isn't in this data. It has monthly pieces and revenue per account and service level only. Want to look at one of these?", options: ["Break down revenue by service level", "Break down revenue by account size", "Show the seasonal pattern"] } };
  }
  if (has(t, /\b(best|good|important|valuable|key) (customers?|accounts?)\b/) && !has(t, /\b(revenue|pieces|volume|grow|rate|price)\b/)) {
    return { clarify: { question: "Best in what sense?", options: ["Largest accounts by revenue", "Fastest-growing accounts", "Highest revenue per piece", "Largest accounts by pieces"] } };
  }
  if (has(t, /compar|\bvs\.?\b|versus/) && mentioned.length === 1) {
    const other = top.find((n) => n !== mentioned[0]);
    return { clarify: { question: `Compare ${mentioned[0]} with which account?`, options: [`Compare ${mentioned[0]} vs ${other}`, `Tell me about ${mentioned[0]}`] } };
  }
  if (has(t, /compar|\bvs\.?\b|versus|against/) && !mentioned.length && s.years.length >= 2 && s.period) {
    // "2026 vs 2025": the overview already compares a year with the one before it.
    return { tool: "overview", input: { period: String(Math.max(...s.years.filter((y) => analyst.labels.some((l) => l.startsWith(String(y)))))) } };
  }
  if (has(t, /compar|\bvs\.?\b|versus/) && !mentioned.length && !has(t, /last year|year|service|level|size|20\d\d/)) {
    return { clarify: { question: "Which accounts should I compare? Name two codes, e.g. C-0001 vs C-0002.", options: [`Compare ${top[0]} vs ${top[1]}`, "Break down revenue by service level"] } };
  }
  if (s.missingYear && !s.period) {
    const prevYear = String(Number(analyst.labels[analyst.nM - 1].slice(0, 4)) - 1);
    return { clarify: { question: `The data covers ${f.range(analyst.labels[0], analyst.labels[analyst.nM - 1])}, so there's nothing for ${s.missingYear}. Want one of these instead?`, options: [...(analyst.labels.some((l) => l.startsWith(prevYear)) ? [`How did ${prevYear} go?`] : []), "How are we doing year to date?", "Forecast the next 12 months"] } };
  }
  if (s.tooFar) {
    return { clarify: { question: `I can forecast up to 18 months ahead (through ${f.month(nextLabels(analyst.labels[analyst.nM - 1], 18)[17])}); further out the range gets too wide to be useful. Want one of these?`, options: ["Forecast the next 18 months", "Forecast the next 12 months"] } };
  }

  // --- intents ---
  const pieces = has(t, /piece|volume|parcel|package/) && !has(t, /revenue|\$|money|sales/);
  if (mentioned.length >= 2 && has(t, /compar|\bvs\.?\b|versus|against|between|\band\b|\bor\b|&/)) return { tool: "compare_customers", input: strip({ customers: mentioned, period }) };
  if (has(t, /\brisk|churn|at.risk|losing|lost|warning|attention|red flag|stopped|worr|concern|\bcall\b|reach out|follow.?up|prioriti|who needs|check in on|new (accounts?|customers?|clients?)|onboard/)) return { tool: "risk_scan", input: {} };
  if (has(t, /\b(top|highest|most|best|rank|ranking|which accounts?|which customers?|who pays?)\b/) && has(t, /per piece|per pc|yield|\brates?\b|\barpp?\b/) && !has(t, /underpric|undercharg|below|gap|discount|lowest|cheap/)) return { tool: "rank_customers", input: strip({ by: "yield", period, service }) };
  if (has(t, /pric|\brates?\b|per piece|yield|discount|undercharg|underpric|overcharg|cheap|expensive|\barpp?\b/)) return { tool: "pricing", input: strip({ service, period }) };
  if (has(t, /fore?c[ae]?a?s?t|predict|projection|future|outlook|expect|\bwill\b|going to be|next (month|quarter|year|\d)|upcoming|plan for|capacity|budget|demand/) || (s.target > 0 && s.horizon)) {
    return { tool: "forecast", input: strip({ customer: carried, service, horizon: horizon ?? 6, metric: pieces ? "pieces" : "both" }) };
  }
  if (has(t, /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (so |that |is |was )?(big|high|low|busy|quiet|strong|weak|slow)|season|busiest|pattern|\bpeak|quiet|slowest|calendar|invoice week|five.week|5.week/)) return { tool: "seasonality", input: strip({ customer: carried, service, metric: has(t, /piece|volume/) ? "pieces" : "revenue" }) };
  if (has(t, /\bby (service|level|size|band)\b|breakdown|break down|\bmix\b|split|concentrat/)) return { tool: "breakdown", input: strip({ dimension: has(t, /size|band|concentrat|tail/) ? "size" : "service", period }) };
  const accountish = has(t, /\b(accounts?|customers?|clients?|shippers?|who|which|top|fastest|winners|gainers|losers|most|biggest|largest)\b/);
  if (accountish && has(t, /grow|fastest|rising|accelerat|momentum|up the most|gaining|winners|gainers|gains/)) return { tool: "rank_customers", input: strip({ by: "growth", period, service }) };
  if (accountish && has(t, /declin|shrink|drop|falling|down the most|losers|slowing/)) return { tool: "rank_customers", input: strip({ by: "decline", period, service }) };
  if (has(t, /\btop\b|largest|biggest|most (revenue|volume|pieces)|rank|who ships|leaders|key accounts|largest accounts/)) {
    return { tool: "rank_customers", input: strip({ by: pieces ? "pieces" : "revenue", period, service, limit: 10 }) };
  }
  if (mentioned.length === 1) return { tool: "customer_profile", input: { customer: mentioned[0] } };
  if (last) {
    // Follow-up like "and for level 2?", "what about 2025?" or "by pieces": reuse the previous analysis with the new scope.
    const rb = t.match(/\b(?:by|in|on) (revenue per piece|rate|yield|pieces|volume|parcels|revenue|growth|gains|decline|losses)\b/);
    const by = rb ? { "revenue per piece": "yield", rate: "yield", yield: "yield", pieces: "pieces", volume: "pieces", parcels: "pieces", revenue: "revenue", growth: "growth", gains: "growth", decline: "decline", losses: "decline" }[rb[1]] : undefined;
    const metric = has(t, /\b(pieces|volume|parcels)\b/) ? "pieces" : has(t, /\brevenue\b/) ? "revenue" : undefined;
    const before = pick(last.tool, last.input);
    const after = pick(last.tool, { ...last.input, ...strip({ service, horizon: s.horizon, period: s.period, by, metric }) });
    if (JSON.stringify(after) !== JSON.stringify(before)) return { tool: last.tool, input: after };
    if (s.period && last.input?.customer) {
      const other = top.find((n) => n !== last.input.customer);
      return { clarify: { question: `Account profiles always cover the last 12 months. For ${s.period}, I can compare ${last.input.customer} with another account or show the whole portfolio.`, options: [`Compare ${last.input.customer} vs ${other} in ${s.period}`, `Largest accounts in ${s.period}`, `How did ${s.period} go?`] } };
    }
  }
  if (has(t, /revenue|sales|pieces|volume|overview|summary|how (are|is|did|was|were|has|have) |went|going|doing|perform|trend|why|drove|driver|change|bridge|year over year|yoy|total|portfolio|grow|declin|shrink/)) {
    // The overview has no service filter: a service-level question gets that level's trend (forecast chart) or the service breakdown.
    if (service) return has(t, /trend|over time|monthly|history/) ? { tool: "forecast", input: strip({ service, horizon: horizon ?? 6, metric: pieces ? "pieces" : "both" }) } : { tool: "breakdown", input: strip({ dimension: "service", period }) };
    return { tool: "overview", input: strip({ period }) };
  }
  if (service) return { tool: "breakdown", input: strip({ dimension: "service", period }) };
  if (ctx.customer) return { tool: "customer_profile", input: { customer: ctx.customer } };
  return { clarify: { question: "I'm not sure what to look at for that. Did you mean one of these?", options: ["How is revenue trending?", "Forecast the next 6 months", "Which accounts need attention?", "Largest accounts by revenue"] } };
}

export async function runLocal({ text, ctx, analyst, emit, last, signal, audit }) {
  const plan = planLocal(text, ctx, analyst, last);
  if (plan.clarify) {
    audit?.("clarify");
    emit("clarify", plan.clarify);
    return last;
  }
  emit("status", { phase: "working", label: TOOL_LABELS[plan.tool] });
  emit("tool", { id: "local-1", name: plan.tool, label: TOOL_LABELS[plan.tool], state: "running" });
  let out;
  try {
    out = runTool(analyst, plan.tool, plan.input);
  } catch (e) {
    emit("tool", { id: "local-1", name: plan.tool, label: TOOL_LABELS[plan.tool], state: "error" });
    emit("text", { delta: e.message });
    return last;
  }
  audit?.(plan.tool);
  emit("tool", { id: "local-1", name: plan.tool, label: TOOL_LABELS[plan.tool], state: "done", title: out.title });
  for (const c of out.charts) emit("chart", c);
  emit("text", { delta: out.narrative });
  await wait(0, signal);
  return plan;
}

function wait(ms, signal) {
  return new Promise((r) => { const t = setTimeout(r, ms); signal?.addEventListener("abort", () => { clearTimeout(t); r(); }, { once: true }); });
}
