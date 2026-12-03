// Seal a CSV export into the vault:  npm run import -- path/to/export.csv
// Columns: month, customer, service_level, pieces, revenue (matched loosely; see README).
// The CSV is read once and never copied; delete it afterwards if it shouldn't stay on disk.
// The previous vault, if any, is kept as vault/volume.vault.bak.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { datasetFromCSV } from "../lib/importer.js";
import { ensurePassphrase, writeVault } from "../lib/vault.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const file = process.argv[2];
if (!file) {
  console.error("Usage: npm run import -- path/to/export.csv");
  process.exit(1);
}

let dataset, summary;
try {
  ({ dataset, summary } = datasetFromCSV(fs.readFileSync(file, "utf8")));
} catch (e) {
  console.error(`Import failed: ${e.message}`);
  process.exit(1);
}

const vault = path.join(root, "vault", "volume.vault");
const existed = fs.existsSync(vault);
writeVault(vault, dataset, ensurePassphrase(path.join(root, ".env")));

const sum = (cube) => cube.flat(2).reduce((a, b) => a + b, 0);
const other = dataset.customers.filter((c) => /^(other|others|all other|rest|long tail)$/i.test(c.name)).length;
console.log(`Sealed ${summary.rows.toLocaleString("en-US")} rows${summary.skipped ? ` (${summary.skipped.toLocaleString("en-US")} skipped)` : ""}`);
console.log(`  Months      ${summary.from} → ${summary.to} (${dataset.months.length})`);
console.log(`  Accounts    ${(summary.customers - other).toLocaleString("en-US")}${other ? " + OTHER long-tail bucket" : ""}`);
console.log(`  Services    ${summary.services.join(", ")}`);
console.log(`  Pieces      ${Math.round(sum(dataset.pieces)).toLocaleString("en-US")}`);
console.log(summary.revenue
  ? `  Revenue     $${Math.round(sum(dataset.revenue)).toLocaleString("en-US")}`
  : "  Revenue     none — no revenue column found, so revenue, pricing and rate views will be empty");
if (existed) console.log("Previous vault kept as vault/volume.vault.bak.");
console.log("Restart the server (or use the Vault panel) to load it.");
