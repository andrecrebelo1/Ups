// Encrypted data vault.
// The dataset only ever exists in plaintext in this process's memory. On disk it is
// gzip-compressed, then sealed with AES-256-GCM using a key derived from VAULT_PASSPHRASE
// via scrypt. The GCM auth tag means any tampering with the file makes it refuse to open.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const FORMAT = "ups-future-vault";
const VERSION = 1;
const AAD = Buffer.from(`${FORMAT}/v${VERSION}`);
const KDF = { N: 2 ** 15, r: 8, p: 1, maxmem: 96 * 1024 * 1024 };

function deriveKey(passphrase, salt, params = KDF) {
  if (!passphrase || passphrase.length < 16) {
    throw new Error("VAULT_PASSPHRASE is missing or shorter than 16 characters.");
  }
  return crypto.scryptSync(passphrase, salt, 32, params);
}

export function seal(dataset, passphrase) {
  const salt = crypto.randomBytes(16);
  const iv = crypto.randomBytes(12);
  const key = deriveKey(passphrase, salt);
  const cipher = crypto.createCipheriv("aes-256-gcm", key, iv);
  cipher.setAAD(AAD);
  const plain = zlib.gzipSync(Buffer.from(JSON.stringify(dataset)), { level: 9 });
  const ct = Buffer.concat([cipher.update(plain), cipher.final()]);
  const tag = cipher.getAuthTag();
  key.fill(0);
  return {
    format: FORMAT,
    version: VERSION,
    cipher: "aes-256-gcm",
    kdf: { name: "scrypt", N: KDF.N, r: KDF.r, p: KDF.p },
    sealedAt: new Date().toISOString(),
    salt: salt.toString("base64"),
    iv: iv.toString("base64"),
    tag: tag.toString("base64"),
    data: ct.toString("base64"),
  };
}

export function unseal(envelope, passphrase) {
  if (envelope?.format !== FORMAT || envelope.version !== VERSION) {
    throw new Error("Not a UPS Future vault file (or unsupported version).");
  }
  const { N, r, p } = envelope.kdf;
  const key = deriveKey(passphrase, Buffer.from(envelope.salt, "base64"), { N, r, p, maxmem: KDF.maxmem });
  const decipher = crypto.createDecipheriv("aes-256-gcm", key, Buffer.from(envelope.iv, "base64"));
  decipher.setAAD(AAD);
  decipher.setAuthTag(Buffer.from(envelope.tag, "base64"));
  let plain;
  try {
    plain = Buffer.concat([decipher.update(Buffer.from(envelope.data, "base64")), decipher.final()]);
  } catch {
    throw new Error("Vault could not be opened: wrong passphrase or the file was modified.");
  } finally {
    key.fill(0);
  }
  return JSON.parse(zlib.gunzipSync(plain).toString("utf8"));
}

export function fingerprint(envelope) {
  return crypto.createHash("sha256").update(envelope.data).digest("hex").slice(0, 16);
}

export function writeVault(file, dataset, passphrase) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const envelope = seal(dataset, passphrase);
  if (fs.existsSync(file)) fs.copyFileSync(file, `${file}.bak`);
  const tmp = `${file}.tmp-${process.pid}`;
  fs.writeFileSync(tmp, JSON.stringify(envelope), { mode: 0o600 });
  fs.renameSync(tmp, file);
  return envelope;
}

export function readVault(file, passphrase) {
  const envelope = JSON.parse(fs.readFileSync(file, "utf8"));
  const dataset = unseal(envelope, passphrase);
  return {
    dataset,
    info: {
      cipher: envelope.cipher,
      kdf: `${envelope.kdf.name} (N=${envelope.kdf.N})`,
      sealedAt: envelope.sealedAt,
      fingerprint: fingerprint(envelope),
      bytes: Buffer.byteLength(envelope.data, "base64"),
    },
  };
}

/** Make sure a passphrase exists; generate one into .env on first run. */
export function ensurePassphrase(envFile) {
  if (process.env.VAULT_PASSPHRASE) return process.env.VAULT_PASSPHRASE;
  const pass = crypto.randomBytes(32).toString("base64url");
  const line = `VAULT_PASSPHRASE=${pass}\n`;
  const existing = fs.existsSync(envFile) ? fs.readFileSync(envFile, "utf8") : "";
  fs.writeFileSync(envFile, existing + (existing && !existing.endsWith("\n") ? "\n" : "") + line, { mode: 0o600 });
  process.env.VAULT_PASSPHRASE = pass;
  return pass;
}
