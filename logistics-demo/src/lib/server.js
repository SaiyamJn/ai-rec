import fs from "node:fs";
import path from "node:path";
import Papa from "papaparse";
import { DOMAINS } from "./domains";

const AIREC_URL = (process.env.AIREC_WEBHOOK_URL || "http://localhost:3001").replace(/\/$/, "");
const TIMEOUT_MS = 35_000;
const UPLOAD_TIMEOUT_MS = 130_000;
const KEY_FILE = process.env.AIREC_KEY_FILE || path.join(process.cwd(), ".airec-key");

/** This website's AiREC API key. It stays on the server: the browser never gets to see it. */
export function apiKey() {
  if (process.env.AIREC_API_KEY) return process.env.AIREC_API_KEY;
  try {
    return fs.readFileSync(/* turbopackIgnore: true */ KEY_FILE, "utf8");
  } catch {
    return ""; // nobody connected AiREC yet
  }
}

export const saveKey = (key) => fs.writeFileSync(KEY_FILE, key);
export const forgetKey = () => fs.rmSync(KEY_FILE, { force: true });

/** Calls AiREC with the API key, sending `json` or a `form`. Resolves to { ok, status, body, ms }, also when it cannot be reached. */
export async function callAirec(url, { key = apiKey(), json, form } = {}) {
  const startedAt = Date.now();
  const done = (ok, status, body) => ({ ok, status, body, ms: Date.now() - startedAt });
  const packed = form && new Response(form); // gives the form its Content-Type
  try {
    const res = await fetch(`${AIREC_URL}${url}`, {
      method: json || form ? "POST" : "GET",
      headers: { "Content-Type": packed?.headers.get("content-type") || "application/json", "x-api-key": key },
      body: packed ? await packed.arrayBuffer() : json && JSON.stringify(json),
      signal: AbortSignal.timeout(form ? UPLOAD_TIMEOUT_MS : TIMEOUT_MS),
    });
    const text = await res.text();
    try {
      return done(res.ok, res.status, JSON.parse(text));
    } catch {
      // AiREC always answers in JSON. Anything else comes from a version without this address, or from another server.
      const error =
        res.status === 404
          ? "This AiREC is an older version that cannot do this yet. Rebuild it with: docker compose up -d --build"
          : `AiREC answered ${res.status} with something this website cannot read.`;
      return done(false, res.status, { error });
    }
  } catch (error) {
    const reason = error.name === "TimeoutError" ? "did not answer in time" : "could not be reached";
    return done(false, 0, { error: `AiREC at ${AIREC_URL} ${reason}.` });
  }
}

export const csvOf = (domain) =>
  fs.readFileSync(path.join(process.cwd(), "data", `${DOMAINS[domain].file}.csv`), "utf8");

/** The rows of one part of the catalogue. */
export const rowsOf = (domain) => Papa.parse(csvOf(domain).trim(), { header: true, dynamicTyping: true }).data;
