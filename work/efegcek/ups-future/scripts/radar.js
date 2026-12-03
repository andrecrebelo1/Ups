// Plug the Radar v3 model into the app.
//   npm run radar          seal radar/outputs/*.csv into vault/radar.vault (no Python needed)
//   npm run radar:model    re-run the Python model on ../../../data/cube.csv first, then seal
// Restart the server afterwards. Without vault/radar.vault the app falls back to Holt-Winters.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { radarFromDir } from "../lib/radar.js";
import { ensurePassphrase, writeVault } from "../lib/vault.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const outDir = path.join(root, "radar", "outputs");

if (args.includes("--model")) {
  const cube = args.find((a) => !a.startsWith("--")) ?? path.resolve(root, "../../../data/cube.csv");
  if (!fs.existsSync(cube)) { console.error(`Cube not found: ${cube}`); process.exit(1); }
  const script = path.join(root, "radar", "radar_v3.py"), cal = path.join(root, "radar", "calendar.csv");
  let ran = null;
  for (const py of ["python3", "python", "py"]) {
    console.log(`Running Radar v3 with ${py} (about a minute)…`);
    ran = spawnSync(py, [script, cube, cal, outDir], { stdio: "inherit" });
    if (!ran.error) break;
  }
  if (!ran || ran.error || ran.status !== 0) {
    console.error("The Python model failed. Needs: pip install numpy pandas lightgbm shap. The committed radar/outputs still work: npm run radar");
    process.exit(1);
  }
}

const data = radarFromDir(outDir);
writeVault(path.join(root, "vault", "radar.vault"), data, ensurePassphrase(path.join(root, ".env")));
const acc = data.accuracy.find((a) => a.model === "radar_ml");
console.log(`Sealed Radar v3: ${Object.keys(data.forecast).length.toLocaleString("en-US")} customers, ${data.months[0]} → ${data.months.at(-1)}, ${data.radar.length} radar rows, ${data.switchers.length} service-level-1 switchers.`);
if (acc) console.log(`Backtest: total ${acc.total_monthly_wape_pct}% · per customer ${acc.per_customer_wape_pct}% (WAPE).`);
console.log("Restart the server (npm start) to use it.");
