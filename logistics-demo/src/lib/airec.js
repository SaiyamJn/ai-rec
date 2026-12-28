"use client";

import { useEffect, useState } from "react";
import { DOMAINS } from "./domains";
import { newId } from "./id";
import { createStore, useValue } from "./store";

const MAX_CALLS = 60;
const WAIT_MS = 250; // changes that follow each other quickly make one request
const OFFLINE = "This website's server is not running.";

/** { connected, name, keyEnd, models, error, unreachable }. Null while it is not known yet. */
export const connection = createStore(null);

/** What was sent to AiREC and what came back, newest first. */
export const calls = createStore([]);

/** Per part of the catalogue: its rows by name. Null while it loads. */
export const catalogue = createStore(null);

const send = (path, method, json) =>
  fetch(path, { method, body: json && JSON.stringify(json) })
    .then((res) => res.json())
    .catch(() => ({ connected: false, unreachable: true, error: OFFLINE, ok: false, body: { error: OFFLINE } }));

/** Resolves to what went wrong, if anything. */
async function connect(method, json) {
  const answer = await send("/api/connection", method, json);
  // A connection that works goes on after a wrong new key, and while AiREC is away for a moment.
  const goesOn = method === "PUT" || (answer.unreachable && connection.get()?.connected);
  if (answer.connected || !goesOn) connection.set(answer);
  return answer.error;
}
export const refresh = () => connect("GET");
export const connectWith = (apiKey) => connect("PUT", { apiKey });
export const trainAgain = () => connect("PATCH");
export const disconnect = () => connect("DELETE");

export async function loadCatalogue() {
  const parts = await send("/api/catalogue", "GET");
  if (!parts.suppliers) return;
  const cityOf = new Map(parts.suppliers.map((row) => [row.item_id, row.city]));
  const byName = ([domain, rows]) => [
    domain,
    new Map(rows.map((row) => [String(row[DOMAINS[domain].key]), { city: cityOf.get(row.supplier_id), ...row }])),
  ];
  catalogue.set(Object.fromEntries(Object.entries(parts).map(byName)));
}

async function call(path, domain, title, json) {
  const reply = await send(`/api/airec/${path}`, "POST", json);
  const { ok, ms, body } = reply;
  const entry = {
    id: newId(),
    at: Date.now(),
    path,
    domain,
    title,
    json,
    ok,
    ms,
    found: ok ? body.recommendations : undefined,
  };
  calls.set((all) => [entry, ...all].slice(0, MAX_CALLS));
  return reply;
}

/** Tells AiREC what the visitor did with an item. Nothing waits for it. */
export function report(type, domain, row, title, fields) {
  const model = connection.get()?.models?.[domain];
  if (model?.status !== "ready") return;
  const item = { item_id: row.item_id, item_title: String(row[DOMAINS[domain].key]) };
  call(`events/${type}`, domain, title, { project_id: model.id, ...item, ...fields });
}

const errorText = ({ body }) =>
  (typeof body?.details === "string" && body.details) || body?.error || "The request failed.";

/**
 * What AiREC recommends for an ask: { items, stale, error, loading, status, again }. It asks by itself whenever the ask
 * changes. Until the new answer is there, `items` are those of the last one, and `stale`.
 */
export function useAdvice({ domain, title, body }, n) {
  const model = useValue(connection)?.models?.[domain];
  const [answer, setAnswer] = useState({});
  const [tries, setTries] = useState(0);
  const status = model?.status;
  const request = JSON.stringify({ project_id: model?.id, ...body, n });
  const attempt = `${tries} ${request}`;

  useEffect(() => {
    if (status !== "ready") return;
    let outdated = false;
    const timer = setTimeout(async () => {
      const reply = await call("recommend", domain, title, JSON.parse(request));
      if ([401, 403, 404].includes(reply.status)) refresh(); // the key or the model is gone
      if (outdated) return;
      setAnswer((before) =>
        reply.ok
          ? { domain, request, attempt, items: reply.body.recommendations }
          : { ...before, attempt, error: errorText(reply) },
      );
    }, WAIT_MS);
    return () => {
      outdated = true;
      clearTimeout(timer);
    };
  }, [status, domain, title, request, attempt]);

  const loading = answer.attempt !== attempt;
  return {
    items: answer.domain === domain ? answer.items : [],
    stale: answer.request !== request,
    error: status === "failed" ? model.error : !loading && answer.error,
    loading,
    status,
    again: () => (status === "failed" ? trainAgain() : setTries((t) => t + 1)),
  };
}
