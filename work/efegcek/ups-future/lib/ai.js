// Advanced engine (OpenAI): a streaming tool-calling loop over the Responses API. The model never
// sees raw rows, only the aggregated results of the analyst tools below (customer names masked
// when they're real names). Requests are sent with store: false, so OpenAI keeps no conversation
// state; the history lives in this server's memory and is re-sent each turn.
import OpenAI from "openai";
import { runTool } from "./engine.js";
import * as f from "./format.js";

export const MODEL = process.env.OPENAI_MODEL || "gpt-6.2-sol";
export const MODEL_LABEL = process.env.OPENAI_MODEL_LABEL || labelFor(MODEL);
// Reasoning effort: none | minimal | low | medium | high | xhigh | max, or "off" for models without reasoning.
const EFFORT = process.env.OPENAI_REASONING_EFFORT || "medium";
const MAX_TURNS = 8;
const MAX_OUTPUT_TOKENS = 32000;

/** "gpt-6.2-sol" → "GPT-6.2 Sol" */
function labelFor(model) {
  const [head, version, ...rest] = model.split("-");
  if (head?.toLowerCase() !== "gpt" || !version) return model;
  return [`GPT-${version}`, ...rest.map((w) => w[0].toUpperCase() + w.slice(1))].join(" ");
}

let client = null;
export function aiAvailable() {
  return Boolean(process.env.OPENAI_API_KEY);
}
function getClient() {
  client ??= new OpenAI({ maxRetries: 2 });
  return client;
}

const period = { type: "string", description: "last12 (default), last6, last3, ytd, all, or a calendar year like 2025" };
const customer = { type: "string", description: "Account code, e.g. C-0001, or OTHER for the long-tail bucket. Omit for the whole portfolio." };
const service = { type: "string", description: "Service level, e.g. 1, 2 or 3 (or its name). Omit for all levels." };
const obj = (properties, required = []) => ({ type: "object", properties, required, additionalProperties: false });

export const TOOLS = [
  { name: "overview", description: "Portfolio financials for a period: revenue, pieces, revenue per piece (all with like-for-like YoY), service-level mix, concentration, and a revenue bridge vs. the prior year split into volume, service mix, rate and invoice-week calendar effects.", input_schema: obj({ period }) },
  { name: "rank_customers", description: "Rank accounts by revenue, pieces, revenue gain (growth), revenue loss (decline) or revenue per piece (yield) for a period, optionally within one service level.", input_schema: obj({ by: { type: "string", enum: ["revenue", "pieces", "growth", "decline", "yield"] }, period, service, limit: { type: "integer", description: "1-50, default 10" } }) },
  { name: "customer_profile", description: "One account in depth: last-12 revenue and pieces with YoY, rank and size band, status (growing/declining/stopped/new), revenue per piece vs. similar-size peers on the same service mix, service mix, revenue bridge, and a 6-month revenue + pieces forecast.", input_schema: obj({ customer }, ["customer"]) },
  { name: "forecast", description: "Forecast monthly revenue and pieces for the next N months with an 80% range, comparison to the same months last year, and backtest accuracy. When Radar v3 is loaded (method starts with Radar v3) forecasts come from a LightGBM model trained across all customers; the OTHER long tail is added with Holt-Winters. Forecasts are made per invoice week and multiplied by the invoice weeks in each future month. Scope by account and/or service level, or omit both for the portfolio.", input_schema: obj({ customer, service, horizon: { type: "integer", description: "Months ahead, 1-18. Default 6." }, metric: { type: "string", enum: ["both", "revenue", "pieces"] } }) },
  { name: "compare_customers", description: "Compare 2-4 accounts side by side: revenue, YoY, pieces, revenue per piece and rate vs. peers, with monthly revenue trend.", input_schema: obj({ customers: { type: "array", items: { type: "string" }, description: "2-4 account codes" }, period }, ["customers"]) },
  { name: "seasonality", description: "Month-of-year seasonal index per invoice week (calendar effects removed), plus which upcoming months have five invoice weeks. For the portfolio, an account or a service level.", input_schema: obj({ customer, service, metric: { type: "string", enum: ["revenue", "pieces"] } }) },
  { name: "breakdown", description: "Revenue, pieces, revenue per piece, share and YoY grouped by service level or by account size band (Top 10, 11-50, 51-200, 201+, long tail).", input_schema: obj({ dimension: { type: "string", enum: ["service", "size"] }, period }) },
  { name: "risk_scan", description: "Accounts predicted by Radar v3 to decline or grow over the next 3 months (with reasons and revenue at risk next quarter), accounts moving volume out of service level 1, plus accounts with warning signs already visible (stopped shipping, revenue down >20%, rate erosion >10%), fast growers and new accounts.", input_schema: obj({ limit: { type: "integer", description: "Max accounts per list, default 8" } }) },
  { name: "pricing", description: "Revenue per piece by service level now vs. a year earlier, and the accounts billing furthest below similar-size peers for the same service mix (gap in dollars).", input_schema: obj({ service, period, limit: { type: "integer", description: "Max accounts, default 8" } }) },
  { name: "ask_clarifying_question", description: "Ask the user one short question back instead of answering, when the request is ambiguous (e.g. 'best customers' could mean revenue, growth or rate), refers to something not in the data, or is missing something you need. Offer 2-4 options the user can click; each option should be a complete question you could answer directly.", input_schema: obj({ question: { type: "string" }, options: { type: "array", items: { type: "string" }, description: "2-4 complete follow-up questions" } }, ["question", "options"]) },
];

// Non-strict schemas keep optional fields optional; validate() below checks every call instead.
const OPENAI_TOOLS = TOOLS.map((t) => ({ type: "function", name: t.name, description: t.description, parameters: t.input_schema, strict: false }));

export const TOOL_LABELS = {
  overview: "Portfolio overview",
  rank_customers: "Ranking accounts",
  customer_profile: "Account profile",
  forecast: "Forecast",
  compare_customers: "Comparison",
  seasonality: "Seasonality",
  breakdown: "Breakdown",
  risk_scan: "Risk scan",
  pricing: "Pricing",
  ask_clarifying_question: "Question",
};

/** Minimal schema check: tools are non-strict, so the API doesn't validate arguments for us. */
function validate(tool, input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) return "input must be an object";
  const { properties, required } = tool.input_schema;
  for (const r of required) if (input[r] == null) return `missing required field "${r}"`;
  for (const [k, v] of Object.entries(input)) {
    const p = properties[k];
    if (!p) return `unknown field "${k}"`;
    if (p.type === "string" && typeof v !== "string") return `"${k}" must be a string`;
    if (p.type === "integer" && !Number.isInteger(v)) return `"${k}" must be an integer`;
    if (p.type === "array" && !(Array.isArray(v) && v.every((x) => typeof x === "string"))) return `"${k}" must be an array of strings`;
    if (p.enum && !p.enum.includes(v)) return `"${k}" must be one of ${p.enum.join(", ")}`;
  }
  return null;
}

export function systemPrompt(analyst, privacy) {
  const cov = analyst.coverage();
  return `You are the analyst inside UPS Future, a tool for a UPS account team. You answer questions about customer revenue and shipping volume, and forecast them.

## Data (reachable only through tools)
- Monthly pieces and revenue (USD) per account and service level, ${f.month(cov.from)} to ${f.month(cov.to)} (${cov.months} months). The latest complete month is ${f.month(cov.to)}; "next month" is the one after it.
- ${cov.accounts.toLocaleString("en-US")} named accounts${analyst.pseudonymised ? ` coded ${analyst.firstCode} to ${analyst.lastCode} (pseudonymised: real names are not available, never guess them)` : ""}${cov.hasOther ? ", plus an OTHER bucket holding the long tail of smaller accounts" : ""}.
- Service levels: ${cov.services.join(", ")}. Their product names aren't in the data; don't guess what they are.
- Revenue can include credits (negative amounts). There are no costs, so profit and margin can't be calculated. No regions, industries, weights, zones or daily data.${cov.invoiceWeekday ? `
- UPS bills weekly, and invoices land on ${cov.invoiceWeekday}s. A month with five ${cov.invoiceWeekday}s books about 25% more than one with four. Tools already compare growth per invoice week (like-for-like) and forecast that way, so say "like-for-like" when it matters.` : ""}
${privacy.enabled ? "- Customer names are masked as aliases like CUST-07. Use the aliases exactly as written." : ""}

## How to answer
- Every number must come from a tool result in this conversation. Never estimate or invent figures.
- If a question is vague, could mean clearly different things, or asks for data that doesn't exist, call ask_clarifying_question instead of guessing. Don't ask when a sensible default exists (e.g. "how are we doing" → overview of the last 12 months).
- Prefer one or two tool calls; run independent ones in parallel.
- Charts and KPI tiles from the tools appear right below your reply. Interpret them rather than repeating every number.
- Write like a sharp financial analyst briefing a sales director. Open with one bold sentence that answers the question with the key number. Then 2-4 short bullets with the drivers. If there's a clear action, end with a line starting **Next step:**.
- Revenue matters most; mention pieces and revenue per piece where they explain the revenue.
- Compact numbers ($1.2B, $14.3M, 845K pieces), one-decimal percentages, month names (Dec 2026). Under 160 words unless asked for depth. No tables unless asked. No emojis. Don't mention tools, the vault or yourself.`;
}

/** An error the turn loop must not retry (the model or API rejected the request). */
const fatal = (message) => Object.assign(new Error(message), { fatal: true });

/**
 * Run one user turn through OpenAI.
 * @param {object} o
 * @param {OpenAI.Responses.ResponseInputItem[]} o.history persistent conversation for this chat (mutated)
 */
export async function runAI({ history, userText, analyst, privacy, emit, signal, audit }) {
  const instructions = systemPrompt(analyst, privacy);
  history.push({ role: "user", content: privacy.mask(userText) });
  const startLen = history.length;

  for (let turn = 0, retries = 0; turn < MAX_TURNS; turn++) {
    emit("status", { phase: "working", label: turn === 0 ? "Working" : "Writing" });
    const textOut = privacy.stream();
    const flush = () => { const t = textOut.flush(); if (t) emit("text", { delta: t }); };
    let response = null;
    try {
      const stream = await getClient().responses.create(
        {
          model: MODEL,
          instructions,
          input: history,
          tools: OPENAI_TOOLS,
          parallel_tool_calls: true,
          max_output_tokens: MAX_OUTPUT_TOKENS,
          store: false,
          ...(EFFORT === "off" ? {} : { reasoning: { effort: EFFORT }, include: ["reasoning.encrypted_content"] }),
          stream: true,
        },
        { signal },
      );
      for await (const event of stream) {
        switch (event.type) {
          case "response.output_item.added":
            if (event.item.type === "function_call" && event.item.name !== "ask_clarifying_question") {
              emit("tool", { id: event.item.call_id, name: event.item.name, label: TOOL_LABELS[event.item.name] ?? event.item.name, state: "running" });
            }
            break;
          case "response.output_text.delta": {
            const t = textOut.push(event.delta);
            if (t) emit("text", { delta: t });
            break;
          }
          case "response.output_text.done":
            flush();
            break;
          case "response.completed":
          case "response.incomplete":
            response = event.response;
            break;
          case "response.failed":
            throw fatal(`OpenAI response failed: ${event.response?.error?.message ?? "unknown error"}`);
          case "error":
            throw fatal(`OpenAI stream error: ${event.message ?? event.code ?? "unknown error"}`);
        }
      }
      flush();
      if (!response) throw new Error("The stream ended before the response completed.");
    } catch (err) {
      if (err.fatal || err instanceof OpenAI.APIError || signal?.aborted || retries >= 2) throw err;
      retries++; // dropped connection or truncated stream: re-issue the turn
      turn--;
      continue;
    }
    retries = 0;

    const output = response.output ?? [];
    const messages = output.filter((i) => i.type === "message");
    const calls = output.filter((i) => i.type === "function_call");

    if (messages.some((m) => m.content?.some((c) => c.type === "refusal"))) {
      emit("text", { delta: "\n\nI can't help with that request." });
      history.push(...messages);
      break;
    }
    if (response.status === "incomplete") {
      // Keep only finished messages: a reasoning item or function call without its follow-up breaks the next request.
      emit("text", { delta: "\n\n_The answer was cut off. Try a narrower question._" });
      history.push(...messages);
      break;
    }
    history.push(...output);
    if (!calls.length) break;

    const results = [];
    let asked = false;
    for (const call of calls) {
      const reply = (out) => results.push({ type: "function_call_output", call_id: call.call_id, output: out });
      let args;
      try {
        args = JSON.parse(call.arguments || "{}");
      } catch {
        reply("Error: the arguments were not valid JSON.");
        emit("tool", { id: call.call_id, name: call.name, label: TOOL_LABELS[call.name] ?? call.name, state: "error" });
        continue;
      }
      if (call.name === "ask_clarifying_question") {
        const q = privacy.unmaskDeep(args ?? {});
        emit("clarify", { question: String(q.question ?? ""), options: Array.isArray(q.options) ? q.options.slice(0, 4).map(String) : [] });
        reply("Shown to the user. Their reply follows.");
        audit?.("clarify");
        asked = true;
        continue;
      }
      const def = TOOLS.find((t) => t.name === call.name);
      const problem = def ? validate(def, args) : `unknown tool ${call.name}`;
      if (problem) {
        reply(`Error: invalid input: ${problem}`);
        emit("tool", { id: call.call_id, name: call.name, label: TOOL_LABELS[call.name] ?? call.name, state: "error" });
        continue;
      }
      try {
        const input = privacy.unmaskDeep(args);
        const out = runTool(analyst, call.name, input);
        audit?.(call.name);
        for (const chart of out.charts) emit("chart", chart);
        reply(privacy.maskJSON(out.data));
        emit("tool", { id: call.call_id, name: call.name, label: TOOL_LABELS[call.name], state: "done", title: out.title });
      } catch (e) {
        reply(`Error: ${privacy.mask(String(e.message))}`);
        emit("tool", { id: call.call_id, name: call.name, label: TOOL_LABELS[call.name] ?? call.name, state: "error" });
      }
    }
    history.push(...results);
    if (asked) break;
  }
  return history.length - startLen;
}
