import fs from "node:fs";
import path from "node:path";

const AIREC_URL = (process.env.AIREC_WEBHOOK_URL || "http://localhost:3001").replace(/\/$/, "");
const TIMEOUT_MS = 35_000;
const KEY_FILE = path.join(process.cwd(), ".airec-key");

/** This website's AiREC API key. It stays on the server: the browser never gets to see it. */
export function apiKey() {
  if (process.env.AIREC_API_KEY) return process.env.AIREC_API_KEY;
  return fs.existsSync(KEY_FILE) ? fs.readFileSync(KEY_FILE, "utf8") : "";
}

export const saveKey = (key) => fs.writeFileSync(KEY_FILE, key);
export const forgetKey = () => fs.rmSync(KEY_FILE, { force: true });

/** Calls AiREC with the API key. Resolves to { ok, status, body, startedAt, finishedAt }, also when it cannot be reached. */
export async function callAirec(url, { key = apiKey(), json } = {}) {
  const startedAt = Date.now();
  try {
    const res = await fetch(`${AIREC_URL}${url}`, {
      method: json ? "POST" : "GET",
      headers: { "Content-Type": "application/json", "x-api-key": key },
      body: json && JSON.stringify(json),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    const text = await res.text();
    let body = text;
    try {
      body = JSON.parse(text);
    } catch {
      // keep the text
    }
    return { ok: res.ok, status: res.status, body, startedAt, finishedAt: Date.now() };
  } catch (error) {
    const reason = error.name === "TimeoutError" ? "did not answer in time" : "could not be reached";
    return {
      ok: false,
      status: 0,
      body: { error: `AiREC at ${AIREC_URL} ${reason}.` },
      startedAt,
      finishedAt: Date.now(),
    };
  }
}
