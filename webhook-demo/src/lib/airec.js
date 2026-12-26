/** Calls AiREC through this website's own server, with JSON or a form with files. Resolves to { ok, status, body, startedAt, finishedAt }. */
export async function airec(path, data) {
  try {
    const body = data instanceof FormData ? data : JSON.stringify(data);
    const res = await fetch(`/api/airec/${path}`, data && { method: "POST", body });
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
