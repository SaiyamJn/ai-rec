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
  /** Puts models that were just trained in front, without waiting for the list to load again. */
  const add = (trained) =>
    setState(({ models }) => ({
      models: [...trained, ...models.filter((m) => !trained.some((t) => t.id === m.id))],
      error: "",
    }));
  return { ...state, add, reload: () => setAttempt((n) => n + 1) };
}

const TYPING_MS = 250;

/** `first`, or once `text` is not one of them, the names the model finds for it. */
export function useChoices(modelId, first, text) {
  const [state, setState] = useState({ found: [] });
  const found = state.modelId === modelId ? state.found : [];
  const known = !text || first.includes(text) || found.includes(text);
  useEffect(() => {
    if (!modelId || known) return;
    let current = true;
    const timer = setTimeout(async () => {
      const reply = await airec(`models/${modelId}/choices?search=${encodeURIComponent(text)}`);
      if (current && reply.ok) setState({ modelId, found: reply.body });
    }, TYPING_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [modelId, known, text]);
  return text && found.length && (found.includes(text) || !first.includes(text)) ? found : first;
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
