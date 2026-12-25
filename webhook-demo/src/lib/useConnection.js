"use client";

import { useEffect, useState } from "react";

const ask = (options) =>
  fetch("/api/connection", options)
    .then((res) => res.json())
    .catch(() => ({ connected: false, error: "This website's server is not running." }));

/** Whether this website has a working API key: { connected, name, webhookUrl, keyEnd, error }. Null while loading. */
export default function useConnection() {
  const [connection, setConnection] = useState(null);

  useEffect(() => {
    const refresh = () => ask().then(setConnection);
    refresh();
    // The webhook address may have changed while the user was on AiREC's website.
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  /** Tries an API key and keeps it if AiREC knows it. Resolves to an error message, or undefined. */
  const connect = async (apiKey) => {
    const answer = await ask({ method: "PUT", body: JSON.stringify({ apiKey }) });
    if (answer.connected) setConnection(answer);
    return answer.error;
  };
  const disconnect = () => ask({ method: "DELETE" }).then(setConnection);

  return { connection, connect, disconnect };
}
