const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

export const int = (n) => Math.round(n).toLocaleString("en-US");
export function compact(n) {
  const a = Math.abs(n), s = n <= -0.5 ? "−" : "";
  if (a >= 1e9) return s + (a / 1e9).toFixed(2).replace(/\.?0+$/, "") + "B";
  if (a >= 1e6) return s + (a / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, "") + "M";
  if (a >= 1e4) return s + (a / 1e3).toFixed(0) + "K";
  return s + int(a);
}
export const money = (n) => (n <= -0.5 ? "−$" : "$") + compact(Math.abs(n));
export const rate = (n) => (n == null || !isFinite(n) ? "n/a" : `$${n.toFixed(2)}`);
export function pct(x, digits = 1) {
  if (x == null || !isFinite(x)) return "n/a";
  const v = Math.abs(x * 100).toFixed(digits);
  if (Number(v) === 0) return `${v}%`;
  return `${x > 0 ? "+" : "−"}${v}%`;
}
export const share = (x, digits = 1) => (x == null || !isFinite(x) ? "n/a" : `${(x * 100).toFixed(digits)}%`);
export const month = (label) => `${MONTHS[Number(label.slice(5, 7)) - 1]} ${label.slice(0, 4)}`;
export const monthShort = (label) => `${MONTHS[Number(label.slice(5, 7)) - 1]} '${label.slice(2, 4)}`;
export const monthName = (i) => MONTHS_LONG[i];
export const range = (a, b) => (a === b ? month(a) : `${month(a)} – ${month(b)}`);
