/** Calls AiREC through this website's own server. Resolves to { ok, status, body, startedAt, finishedAt }. */
export async function airec(path, json) {
  try {
    const res = await fetch(`/api/airec/${path}`, json && { method: "POST", body: JSON.stringify(json) });
    return await res.json();
  } catch {
    const now = Date.now();
    return {
      ok: false,
      status: 0,
      body: { error: "This website's server is not running." },
      startedAt: now,
      finishedAt: now,
    };
  }
}

export function errorText({ body }) {
  const details = typeof body?.details === "string" ? body.details : "";
  return details || body?.error || "The request failed.";
}
