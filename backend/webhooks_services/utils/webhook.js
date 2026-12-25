import crypto from "crypto";
import axios from "axios";

const TIMEOUT_MS = 10000;
const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];

/** In a container "localhost" is the container itself. WEBHOOK_LOCALHOST names the computer it runs on instead. */
function reachable(url) {
  const target = new URL(url);
  if (process.env.WEBHOOK_LOCALHOST && LOCAL_HOSTS.includes(target.hostname)) target.hostname = process.env.WEBHOOK_LOCALHOST;
  return target.href;
}

/**
 * Posts an event to an app's webhook URL, once. X-AiREC-Signature lets the receiver check who sent it: the
 * HMAC-SHA256 of the body with the app's API key. Resolves to { ok, status, error } and never rejects.
 */
export async function deliver(app, event) {
  const body = JSON.stringify(event);
  const signature = crypto.createHmac("sha256", app.api_key).update(body).digest("hex");
  let status = null;
  let error = null;
  try {
    const res = await axios.post(reachable(app.webhook_url), body, {
      headers: { "Content-Type": "application/json", "X-AiREC-Signature": `sha256=${signature}` },
      timeout: TIMEOUT_MS,
      validateStatus: () => true,
    });
    status = res.status;
    if (status < 200 || status >= 300) error = `It answered with status ${status}.`;
  } catch (err) {
    error = err.code === "ECONNABORTED" ? `No answer within ${TIMEOUT_MS / 1000} seconds.` : `Nothing answers there (${err.code || err.message}).`;
  }
  if (error) console.warn(`Webhook "${event.event}" to ${app.app_name} at ${app.webhook_url} failed. ${error}`);
  return { ok: !error, status, error };
}
