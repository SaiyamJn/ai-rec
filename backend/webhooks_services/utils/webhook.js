import crypto from "crypto";
import dns from "dns";
import http from "http";
import https from "https";
import net from "net";
import axios from "axios";

const TIMEOUT_MS = 10000;
const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];

// On a public server anyone who signs up picks a webhook URL, so WEBHOOK_PUBLIC_ONLY=true keeps those requests
// away from the server itself and its private network. It is off by default for webhooks to apps on this computer.
const PUBLIC_ONLY = process.env.WEBHOOK_PUBLIC_ONLY === "true";
const PRIVATE = new net.BlockList();
for (const range of [
  "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24",
  "192.168.0.0/16", "198.18.0.0/15", "224.0.0.0/4", "240.0.0.0/4",
  "::/96", "64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "fc00::/7", "fe80::/10", "ff00::/8",
]) {
  const [address, prefix] = range.split("/");
  PRIVATE.addSubnet(address, Number(prefix), net.isIPv6(address) ? "ipv6" : "ipv4");
}
const isPrivate = (address) => PRIVATE.check(address, net.isIPv6(address) ? "ipv6" : "ipv4");
const privateError = () => Object.assign(new Error("private address"), { code: "EPRIVATE" });

/** Checks the address that is really connected to, so a name cannot pass a check first and change afterwards. */
function publicLookup(hostname, options, callback) {
  dns.lookup(hostname, options, (err, address, family) => {
    if (err) return callback(err);
    const found = Array.isArray(address) ? address.map((entry) => entry.address) : [address];
    if (found.some(isPrivate)) return callback(privateError());
    callback(null, address, family);
  });
}
const publicAgents = PUBLIC_ONLY && {
  httpAgent: new http.Agent({ lookup: publicLookup }),
  httpsAgent: new https.Agent({ lookup: publicLookup }),
  proxy: false,
};

/** In a container "localhost" is the container itself. WEBHOOK_LOCALHOST names the computer it runs on instead. */
function reachable(url) {
  const target = new URL(url);
  if (process.env.WEBHOOK_LOCALHOST && LOCAL_HOSTS.includes(target.hostname)) target.hostname = process.env.WEBHOOK_LOCALHOST;
  // Addresses written as numbers are never looked up
  const address = target.hostname.replace(/^\[|\]$/g, "");
  if (PUBLIC_ONLY && net.isIP(address) && isPrivate(address)) throw privateError();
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
      maxRedirects: 0, // a redirect could lead to a private address
      ...publicAgents,
      validateStatus: () => true,
    });
    status = res.status;
    if (status < 200 || status >= 300) error = `It answered with status ${status}.`;
  } catch (err) {
    if (err.code === "EPRIVATE") error = "Webhook URLs must be public addresses.";
    else error = err.code === "ECONNABORTED" ? `No answer within ${TIMEOUT_MS / 1000} seconds.` : `Nothing answers there (${err.code || err.message}).`;
  }
  if (error) console.warn(`Webhook "${event.event}" to ${app.app_name} at ${app.webhook_url} failed. ${error}`);
  return { ok: !error, status, error };
}
