"use client";

import { useEffect, useState } from "react";
import { airec, errorText } from "./airec";
import { sortFilters } from "./filters";

/** The trained models this app may use. `version` reloads them when it changes. */
export function useModels(connected, version) {
  const [state, setState] = useState({ models: [], error: "" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!connected) return;
    let current = true;
    airec("models").then((reply) => {
      if (current) setState(reply.ok ? { models: reply.body, error: "" } : { models: [], error: errorText(reply) });
    });
    return () => {
      current = false;
    };
  }, [connected, version, attempt]);
  return { ...state, reload: () => setAttempt((n) => n + 1) };
}

/** What a request to one model can contain: { items, users, filters }. Null while loading. */
export function useInputs(connected, modelId) {
  const [state, setState] = useState({ modelId: null });
  useEffect(() => {
    if (!connected || !modelId) return;
    let current = true;
    airec(`models/${modelId}`).then((reply) => {
      if (!current) return;
      setState({
        modelId,
        inputs: reply.ok ? { ...reply.body, filters: sortFilters(reply.body.filters) } : null,
        error: reply.ok ? "" : errorText(reply),
      });
    });
    return () => {
      current = false;
    };
  }, [connected, modelId]);
  const loaded = state.modelId === modelId;
  return { inputs: loaded ? state.inputs : null, error: loaded ? state.error : "" };
}
