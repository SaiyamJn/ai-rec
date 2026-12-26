import { apiKey, callAirec, forgetKey, saveKey } from "@/lib/server";

export const dynamic = "force-dynamic";

/** What the page may know about the key: which app it belongs to, where its webhooks go, and how it ends. */
async function describe(key) {
  if (!key) return Response.json({ connected: false });
  const { ok, status, body } = await callAirec("/api/me", { key });
  if (ok)
    return Response.json({ connected: true, name: body.app_name, webhookUrl: body.webhook_url, keyEnd: key.slice(-4) });
  const refused = status === 401 || status === 403;
  const error = refused
    ? "AiREC does not know this API key."
    : body.error || `AiREC answered ${status}. It may need an update.`;
  return Response.json({ connected: false, error }, { status: refused ? 400 : 502 });
}

export const GET = () => describe(apiKey());

export async function PUT(request) {
  const key = String((await request.json()).apiKey || "").trim();
  if (!/^[\w-]{8,200}$/.test(key))
    return Response.json({ connected: false, error: "That is not an API key." }, { status: 400 });
  const answer = await describe(key);
  if (answer.ok) saveKey(key);
  return answer;
}

/** Tells AiREC where to send this app's webhooks. */
export async function PATCH(request) {
  const { webhookUrl } = await request.json();
  const { ok, body } = await callAirec("/api/me", { method: "PATCH", json: { webhook_url: webhookUrl } });
  return ok ? describe(apiKey()) : Response.json({ connected: false, error: body.error }, { status: 502 });
}

export function DELETE() {
  forgetKey();
  return Response.json({ connected: false });
}
