"use client";

import { useEffect, useState } from "react";
import { newId } from "@/lib/id";
import { airec, errorText } from "./airec";

const RESULTS = 8; // unless the message asks for a number
const SILENT = { turns: [], message: "", active: null };

/**
 * A conversation with AiREC's agent about each model. `turns` are { text, call }: `call` is missing until the answer
 * is there. `message` is what is being typed, `active` the picked result of the last answer that has any.
 * `onAnswer` gets every call that brought recommendations.
 */
export default function useAgent(modelId, open, onAnswer) {
  const [talks, setTalks] = useState({}); // by model
  const [guide, setGuide] = useState({}); // what can be asked: { modelId, about, examples } or { modelId, error }

  useEffect(() => {
    if (!open || !modelId) return;
    let current = true;
    airec(`models/${modelId}/examples`).then((reply) => {
      if (current) setGuide({ modelId, ...(reply.ok ? reply.body : { error: errorText(reply) }) });
    });
    return () => {
      current = false;
    };
  }, [open, modelId]);

  const talk = talks[modelId] || SILENT;
  const change = (changes) => setTalks((all) => ({ ...all, [modelId]: { ...(all[modelId] || SILENT), ...changes } }));

  const ask = async (text) => {
    const { turns, sessionId = newId() } = talk;
    const json = {
      project_id: modelId,
      message: text,
      session_id: sessionId, // so that the next message can build on this one
      n: RESULTS,
      correlation_id: newId(), // comes back in the webhook
    };
    change({ sessionId, turns: [...turns, { text }], thinking: true, message: "", error: "" });
    const reply = await airec("agent", json);
    if (!reply.ok) return change({ turns, thinking: false, message: text, error: errorText(reply) });
    const call = { ...reply, path: "agent", json };
    const found = reply.body.recommendations.length > 0;
    change({ turns: [...turns, { text, call }], thinking: false, ...(found && { active: null }) });
    if (found) onAnswer(call);
  };

  return {
    ...talk,
    guide: guide.modelId === modelId ? guide : null,
    latest: talk.turns.findLast((turn) => turn.call?.body.recommendations.length)?.call,
    ask,
    setMessage: (message) => change({ message }),
    setActive: (active) => change({ active }),
    startOver: () => setTalks((all) => ({ ...all, [modelId]: SILENT })),
    forgetAll: () => setTalks({}),
  };
}
