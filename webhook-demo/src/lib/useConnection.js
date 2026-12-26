"use client";

import { useEffect, useState } from "react";

const ask = (method, json) =>
  fetch("/api/connection", { method, body: json && JSON.stringify(json) })
    .then((res) => res.json())
    .catch(() => ({ connected: false, error: "This website's server is not running." }));

export const webhookAddress = () => `${window.location.origin}/api/webhook`;

/** Whether a webhook address is this website's. The host may differ: this computer has several names. */
const isHere = (url) => {
  const place = (link) => new URL(link).port + new URL(link).pathname;
  return URL.canParse(url) && place(url) === place(webhookAddress());
};

const withPlace = (answer) => ({ ...answer, receives: isHere(answer.webhookUrl) });

/** Tells AiREC to send this app's webhooks here. Resolves to the connection, or to one with only an error. */
const claim = () => ask("PATCH", { webhookUrl: webhookAddress() });

/** The connection. An app that has no webhook address yet gets this website's: nobody else is waiting for its webhooks. */
async function settle(answer) {
  if (!answer.connected || answer.webhookUrl) return withPlace(answer);
  const claimed = await claim(); // fails with an AiREC from before this was possible
  return withPlace(claimed.connected ? claimed : answer);
}

/** Whether this website has a working API key: { connected, name, webhookUrl, receives, keyEnd, error }. Null while loading. */
export default function useConnection() {
  const [connection, setConnection] = useState(null);

  useEffect(() => {
    const refresh = () => ask("GET").then(settle).then(setConnection);
    refresh();
    // The webhook address may have changed while the user was on AiREC's website.
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  /** Tries an API key and keeps it if AiREC knows it. Resolves to an error message, or undefined. */
  const connect = async (apiKey) => {
    const answer = await ask("PUT", { apiKey });
    if (answer.connected) setConnection(await settle(answer));
    return answer.error;
  };
  const disconnect = () => ask("DELETE").then(setConnection);
  /** Moves the app's webhooks here, from wherever they go now. Resolves to an error message, or undefined. */
  const receive = async () => {
    const answer = await claim();
    if (answer.connected) setConnection(withPlace(answer));
    return answer.error;
  };

  return { connection, connect, disconnect, receive };
}
