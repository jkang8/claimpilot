/**
 * Validates TZAFON_API_KEY from project .env against Lightcone's OpenAI-compatible API.
 * Usage: node scripts/test-lightcone-auth.mjs
 */
import { readFileSync, existsSync } from "fs";
import { dirname, join } from "path";
import { fileURLToPath } from "url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const envPath = join(root, ".env");

if (!existsSync(envPath)) {
  console.error("Missing .env at", envPath, "— cp .env.example .env");
  process.exit(1);
}

for (const line of readFileSync(envPath, "utf8").split("\n")) {
  const trimmed = line.trim();
  if (!trimmed || trimmed.startsWith("#")) continue;
  const eq = trimmed.indexOf("=");
  if (eq <= 0) continue;
  const key = trimmed.slice(0, eq).trim();
  let val = trimmed.slice(eq + 1).trim();
  if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
    val = val.slice(1, -1);
  }
  if (!process.env[key]) process.env[key] = val;
}

const apiKey = process.env.TZAFON_API_KEY;
if (!apiKey) {
  console.error("TZAFON_API_KEY is empty or missing in .env");
  process.exit(1);
}

const url = "https://api.tzafon.ai/v1/chat/completions";
const body = JSON.stringify({
  model: "tzafon.northstar-cua-fast",
  messages: [{ role: "user", content: "Reply with exactly the two characters OK and nothing else." }],
  max_tokens: 16,
});

const res = await fetch(url, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${apiKey}`,
    "Content-Type": "application/json",
  },
  body,
});

const raw = await res.text();
let message = raw;
try {
  const json = JSON.parse(raw);
  message = json?.choices?.[0]?.message?.content ?? JSON.stringify(json).slice(0, 400);
  if (!res.ok && json?.error?.message) {
    message = json.error.message;
  }
} catch {
  // keep raw excerpt
}

if (!res.ok) {
  console.error("Lightcone API request failed:", res.status, message);
  process.exit(2);
}

console.log("Lightcone chat API OK:", String(message).trim());
