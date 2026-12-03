// Name masking. When OpenAI is the engine, real customer names never leave this machine:
// outgoing text and tool results carry aliases (CUST-07); the model's streamed reply is
// un-masked on the way back to the browser.
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export class Privacy {
  constructor(customers, enabled = true) {
    this.enabled = enabled;
    this.width = Math.max(2, String(customers.length).length);
    this.aliases = customers.map((_, i) => `CUST-${String(i + 1).padStart(this.width, "0")}`);
    this.names = customers.map((c) => c.name);
    this.byAlias = new Map(this.aliases.map((a, i) => [a, this.names[i]]));
    // Longest names first so "Northwind Outfitters" wins over "Northwind".
    const pairs = [];
    customers.forEach((c, i) => {
      pairs.push([c.name, this.aliases[i]]);
      const first = c.name.split(/\s+/)[0].replace(/[^A-Za-z0-9&'-]/g, "");
      const unique = customers.filter((o) => o.name.split(/\s+/)[0].replace(/[^A-Za-z0-9&'-]/g, "") === first).length === 1;
      if (unique && first.length >= 4) pairs.push([first, this.aliases[i]]);
    });
    pairs.sort((a, b) => b[0].length - a[0].length);
    this.patterns = pairs.map(([name, alias]) => [new RegExp(`(?<![A-Za-z0-9])${esc(name)}(?![A-Za-z0-9])`, "gi"), alias]);
    this.aliasRe = new RegExp(`CUST-\\d{${this.width}}`, "g");
    this.partialRe = new RegExp(`C(?:U(?:S(?:T(?:-\\d{0,${this.width - 1}})?)?)?)?$`);
  }

  mask(text) {
    if (!this.enabled || !text) return text;
    let out = text;
    for (const [re, alias] of this.patterns) out = out.replace(re, alias);
    return out;
  }

  /** Mask an object's JSON (exact names only — tool output is ours, so names are exact). */
  maskJSON(obj) {
    let s = JSON.stringify(obj);
    if (!this.enabled) return s;
    this.names
      .map((n, i) => [JSON.stringify(n).slice(1, -1), this.aliases[i]])
      .sort((a, b) => b[0].length - a[0].length)
      .forEach(([n, a]) => { s = s.split(n).join(a); });
    return s;
  }

  unmask(text) {
    if (!this.enabled || !text) return text;
    return text.replace(this.aliasRe, (a) => this.byAlias.get(a) ?? a);
  }

  unmaskDeep(value) {
    if (!this.enabled) return value;
    return JSON.parse(this.unmask(JSON.stringify(value)));
  }

  /** Streaming un-masker: holds back a trailing partial alias until it is complete. */
  stream() {
    let buf = "";
    return {
      push: (delta) => {
        buf += delta;
        if (!this.enabled) { const out = buf; buf = ""; return out; }
        const m = buf.match(this.partialRe);
        const cut = m ? buf.length - m[0].length : buf.length;
        const out = this.unmask(buf.slice(0, cut));
        buf = buf.slice(cut);
        return out;
      },
      flush: () => { const out = this.unmask(buf); buf = ""; return out; },
    };
  }

  roster(customers) {
    return customers.map((c, i) => `${this.enabled ? this.aliases[i] : c.name} — ${c.industry}, ${c.region}, ${c.tier}`).join("\n");
  }
}
