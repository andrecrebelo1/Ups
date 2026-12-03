// Demand forecasting.
// Primary model: Holt-Winters with multiplicative 12-month seasonality and a damped trend,
// parameters chosen by grid search on one-step-ahead relative error. Series that are too
// short (e.g. a customer onboarded mid-history) borrow the portfolio's seasonal shape and
// fit a damped Holt trend on the deseasonalized values. Every forecast carries an 80%
// interval and, where history allows, a 6-month holdout backtest.

const Z80 = 1.2816;
const GRID = {
  alpha: [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9],
  beta: [0, 0.03, 0.08, 0.15, 0.25],
  gamma: [0.05, 0.1, 0.2, 0.3, 0.45],
  phi: [0.85, 0.92, 0.98],
};

const mean = (a) => a.reduce((s, v) => s + v, 0) / (a.length || 1);

function hwRun(y, m, { alpha, beta, gamma, phi }) {
  const seasons = Math.floor(y.length / m);
  const seasonMeans = [];
  for (let k = 0; k < seasons; k++) seasonMeans.push(mean(y.slice(k * m, k * m + m)));
  let level = seasonMeans[0];
  let trend = seasons > 1 ? (seasonMeans[1] - seasonMeans[0]) / m : 0;
  const s = new Array(m).fill(0).map((_, i) => {
    let acc = 0;
    for (let k = 0; k < seasons; k++) acc += y[k * m + i] / seasonMeans[k];
    return acc / seasons;
  });
  let sse = 0;
  const rel = [];
  for (let t = 0; t < y.length; t++) {
    const si = t % m;
    const yhat = (level + phi * trend) * s[si];
    if (t >= m) {
      const e = (y[t] - yhat) / Math.max(yhat, 1e-9);
      rel.push(e);
      sse += e * e;
    }
    const newLevel = alpha * (y[t] / s[si]) + (1 - alpha) * (level + phi * trend);
    trend = beta * (newLevel - level) + (1 - beta) * phi * trend;
    s[si] = gamma * (y[t] / Math.max(newLevel, 1e-9)) + (1 - gamma) * s[si];
    level = newLevel;
  }
  return { level, trend, s, sse, rel, n: y.length };
}

function hwForecast(state, m, phi, h) {
  const out = [];
  let damp = 0;
  for (let k = 1; k <= h; k++) {
    damp += phi ** k;
    out.push(Math.max(0, (state.level + damp * state.trend) * state.s[(state.n + k - 1) % m]));
  }
  return out;
}

function fitHW(y, m) {
  let best = null;
  for (const alpha of GRID.alpha)
    for (const beta of GRID.beta)
      for (const gamma of GRID.gamma)
        for (const phi of GRID.phi) {
          const st = hwRun(y, m, { alpha, beta, gamma, phi });
          if (!best || st.sse < best.state.sse) best = { state: st, params: { alpha, beta, gamma, phi } };
        }
  return best;
}

function fitHolt(y) {
  let best = null;
  for (const alpha of GRID.alpha)
    for (const beta of GRID.beta)
      for (const phi of GRID.phi) {
        let level = y[0];
        let trend = y.length > 1 ? y[1] - y[0] : 0;
        let sse = 0;
        const rel = [];
        for (let t = 1; t < y.length; t++) {
          const yhat = level + phi * trend;
          const e = (y[t] - yhat) / Math.max(yhat, 1e-9);
          rel.push(e);
          sse += e * e;
          const nl = alpha * y[t] + (1 - alpha) * (level + phi * trend);
          trend = beta * (nl - level) + (1 - beta) * phi * trend;
          level = nl;
        }
        if (!best || sse < best.sse) best = { level, trend, sse, rel, params: { alpha, beta, phi } };
      }
  return best;
}

function holtForecast(fit, h) {
  const out = [];
  let damp = 0;
  for (let k = 1; k <= h; k++) {
    damp += fit.params.phi ** k;
    out.push(Math.max(0, fit.level + damp * fit.trend));
  }
  return out;
}

/** Calendar seasonal index (Jan..Dec → multiplier) from a long series, via ratio to 12-mo centered MA. */
export function calendarSeasonality(y, labels) {
  const buckets = Array.from({ length: 12 }, () => []);
  for (let t = 6; t < y.length - 6; t++) {
    let ma = 0;
    for (let k = -6; k <= 6; k++) ma += (k === -6 || k === 6 ? 0.5 : 1) * y[t + k];
    ma /= 12;
    if (ma > 0) buckets[monthOf(labels[t])].push(y[t] / ma);
  }
  // Fall back to raw month means if the series is too short for a centered MA.
  if (buckets.some((b) => b.length === 0)) {
    const total = mean(y.filter((v) => v > 0)) || 1;
    y.forEach((v, t) => v > 0 && buckets[monthOf(labels[t])].push(v / total));
  }
  const idx = buckets.map((b) => (b.length ? mean(b) : 1));
  const norm = mean(idx);
  return idx.map((v) => v / norm);
}

export const monthOf = (label) => Number(label.slice(5, 7)) - 1;

export function nextLabels(lastLabel, h) {
  let y = Number(lastLabel.slice(0, 4));
  let m = Number(lastLabel.slice(5, 7));
  const out = [];
  for (let k = 0; k < h; k++) {
    m++;
    if (m > 12) { m = 1; y++; }
    out.push(`${y}-${String(m).padStart(2, "0")}`);
  }
  return out;
}

/** Seasonal naïve × trailing year-over-year growth: same month last year, scaled by recent YoY momentum. */
function seasonalNaiveGrowth(y, h) {
  const n = y.length;
  const recent = y.slice(n - 6).reduce((a, b) => a + b, 0);
  const yearAgo = y.slice(n - 18, n - 12).reduce((a, b) => a + b, 0);
  const g = Math.min(1.6, Math.max(0.5, recent / Math.max(yearAgo, 1)));
  const out = [];
  for (let k = 0; k < h; k++) out.push((k < 12 ? y[n - 12 + k] : out[k - 12]) * g);
  return out;
}

function core(y, labels, h, portfolioSeason) {
  const m = 12;
  if (y.length >= 2 * m && y.every((v) => v > 0)) {
    const { state, params } = fitHW(y, m);
    const hw = hwForecast(state, m, params.phi, h);
    const sng = seasonalNaiveGrowth(y, h);
    // Equal-weight ensemble: HW adapts the level, the seasonal-naïve leg anchors to last year's shape and momentum.
    return {
      values: hw.map((v, k) => 0.5 * v + 0.5 * sng[k]),
      rel: state.rel.slice(-12),
      method: "Ensemble: Holt-Winters (damped) + seasonal naïve × YoY trend",
      params,
    };
  }
  // Short or partial history: borrow portfolio seasonality, fit damped Holt on the deseasonalized series.
  const season = portfolioSeason ?? calendarSeasonality(y, labels);
  const ds = y.map((v, t) => v / season[monthOf(labels[t])]);
  const fit = fitHolt(ds);
  const fl = nextLabels(labels[labels.length - 1], h);
  return {
    values: holtForecast(fit, h).map((v, k) => v * season[monthOf(fl[k])]),
    rel: fit.rel.slice(-12),
    method: "Damped Holt trend × portfolio seasonality",
    params: fit.params,
  };
}

/**
 * Forecast a monthly series.
 * @param {number[]} series monthly values (oldest → newest)
 * @param {string[]} labels "YYYY-MM" for each value
 * @param {number} horizon months ahead
 * @param {number[]} [portfolioSeason] Jan..Dec multipliers to use for short series
 */
export function forecastSeries(series, labels, horizon = 6, portfolioSeason) {
  const h = Math.max(1, Math.min(24, Math.round(horizon)));
  const futureLabels = nextLabels(labels[labels.length - 1], h);

  // Trim leading zeros (customer not yet onboarded).
  let first = series.findIndex((v) => v > 0);
  if (first < 0) first = series.length - 1;
  const y = series.slice(first);
  const lab = labels.slice(first);

  // Detect a customer that has effectively stopped shipping.
  const peak = Math.max(...y.map((_, i) => mean(y.slice(Math.max(0, i - 2), i + 1))));
  const recent = mean(y.slice(-2));
  if (y.length >= 3 && recent < 0.25 * peak) {
    const last = y[y.length - 1];
    return {
      labels: futureLabels,
      values: futureLabels.map(() => last),
      lo: futureLabels.map(() => last * 0.6),
      hi: futureLabels.map(() => last * 1.4),
      method: "Run-rate hold (volume collapsed vs. history)",
      backtest: null,
      note: `Recent volume is ${Math.round((recent / peak) * 100)}% of its prior peak — treated as a lost/churning account; forecast holds the current run-rate.`,
    };
  }

  if (y.length < 4) {
    const last = y[y.length - 1] ?? 0;
    return { labels: futureLabels, values: futureLabels.map(() => last), lo: futureLabels.map(() => last * 0.7), hi: futureLabels.map(() => last * 1.3), method: "Run-rate (too little history)", backtest: null };
  }

  const fit = core(y, lab, h, portfolioSeason);
  const sigma = Math.sqrt(mean(fit.rel.map((e) => e * e))) || 0.05;
  const lo = [], hi = [];
  fit.values.forEach((v, k) => {
    const w = Z80 * sigma * Math.sqrt(1 + 0.35 * k);
    lo.push(Math.max(0, v * (1 - w)));
    hi.push(v * (1 + w));
  });

  // Holdout backtest: refit without the last 6 months and score against them.
  let backtest = null;
  const hold = 6;
  if (y.length >= 18 + hold) {
    const bt = core(y.slice(0, -hold), lab.slice(0, -hold), hold, portfolioSeason);
    const actual = y.slice(-hold);
    const mape = mean(actual.map((a, i) => Math.abs(a - bt.values[i]) / Math.max(a, 1)));
    backtest = { months: hold, mape, accuracy: Math.max(0, 1 - mape) };
  }

  return { labels: futureLabels, values: fit.values, lo, hi, method: fit.method, params: fit.params, sigma, backtest };
}
