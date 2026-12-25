/** The events AiREC sends. */
export const EVENTS = { recommendations: "Recommendations", model_ready: "Model ready", test: "Test from AiREC" };

export const eventOf = ({ body }) => (EVENTS[body?.event] ? body.event : "other");

/** The request whose result this webhook repeats, if this page sent it. */
export const matchingCall = ({ body }, calls) =>
  (body?.correlation_id && calls.find((call) => call.json.correlation_id === body.correlation_id)) || null;

export const itemName = (r) => String(r.title ?? r.item_id ?? "Unnamed item");

/** "97%". Only a perfect score shows as 100%. */
export const matchPercent = (score) => `${score < 1 ? Math.min(Math.round(score * 100), 99) : 100}%`;
