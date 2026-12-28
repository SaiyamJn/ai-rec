import { findModels, forgetFailures } from "@/lib/models";
import { apiKey, callAirec, forgetKey, saveKey } from "@/lib/server";

export const dynamic = "force-dynamic";

const refuse = (status, answer) => Response.json({ connected: false, ...answer }, { status });

/** What the page may know about the key: which app it belongs to, how it ends, and the models this website uses with it. */
async function describe(key, onAccepted) {
  if (!key) return Response.json({ connected: false });
  const keyEnd = key.slice(-4);
  const { ok, status, body } = await callAirec("/api/me", { key });
  if (status === 401 || status === 403) return refuse(400, { error: "AiREC does not know this API key." });
  if (!ok) return refuse(502, { error: body.error || `AiREC answered ${status}.`, unreachable: true, keyEnd });
  onAccepted?.();
  try {
    return Response.json({ connected: true, name: body.app_name, keyEnd, models: await findModels(key) });
  } catch (error) {
    return refuse(502, { error: error.message, unreachable: true, keyEnd });
  }
}

export const GET = () => describe(apiKey());

export async function PUT(request) {
  const key = String((await request.json()).apiKey || "").trim();
  if (!/^[\w-]{8,200}$/.test(key)) return refuse(400, { error: "That is not an API key." });
  return describe(key, () => saveKey(key));
}

/** Tries again to train the models that failed. */
export function PATCH() {
  forgetFailures();
  return describe(apiKey());
}

export function DELETE() {
  forgetKey();
  return describe(apiKey()); // still there when it comes from the environment
}
