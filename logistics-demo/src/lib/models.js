import { DOMAINS } from "./domains";
import { callAirec, csvOf, rowsOf } from "./server";

const APP = "Cargo Desk";

/** What is known about the models, for one API key. On globalThis because each route is bundled separately. */
const memory = (globalThis.__cargoModels ??= { key: "", models: {}, looking: null });

/** Whether a model on AiREC was trained on this platform's own rows: it knows one of them by name. */
async function holdsOurs(key, domain, id) {
  const name = String(rowsOf(domain).at(-1)[DOMAINS[domain].key]);
  const { ok, body } = await callAirec(`/api/models/${id}/choices?search=${encodeURIComponent(name)}`, { key });
  return ok && body.includes(name);
}

/** Has AiREC train a model on this part of the catalogue. */
async function upload(key, domain) {
  const { file, key: name } = DOMAINS[domain];
  const form = new FormData();
  form.append("project_name", `${APP} ${domain}`);
  form.append("content_file", new Blob([csvOf(domain)], { type: "text/csv" }), `${file}.csv`);
  form.append("content_schema_json", JSON.stringify({ item_id: "item_id", item_title: name, target_column: name }));
  const { ok, body } = await callAirec("/api/models", { key, form });
  return ok ? { id: body.id } : { status: "failed", error: body.details || body.error };
}

/** Starts the training without waiting for it. The model gets its id as soon as AiREC has the data. */
function train(key, domain) {
  const model = { status: "training" };
  upload(key, domain).then((news) => Object.assign(model, news));
  return model;
}

/** The model for one part of the catalogue: the one in use, else one that AiREC already has, else a new one. */
async function modelFor(key, domain, ready) {
  const known = memory.models[domain];
  if (known) {
    if (known.status === "failed" || !known.id) return known;
    if (ready.some(({ id }) => id === known.id)) return { id: known.id, status: "ready" };
    // It is still learning, is being retrained, or is gone
    const { ok, status, body } = await callAirec(`/api/models/${known.id}`, { key });
    if (ok) return { id: known.id, status: body.status, error: body.error };
    if (status !== 404) return known;
    if (known.status === "training") return { status: "failed", error: "The model was removed on AiREC." };
  }
  const candidates = ready.filter(
    (m) => DOMAINS[domain].hint.test(m.name) && /^(hybrid|parameter_driven)$/.test(m.model_type),
  );
  for (const { id } of candidates) if (await holdsOurs(key, domain, id)) return { id, status: "ready" };
  return train(key, domain);
}

async function look(key) {
  if (memory.key !== key) Object.assign(memory, { key, models: {} });
  const { ok, body } = await callAirec("/api/models", { key });
  if (!ok) throw new Error(body.error);
  const found = await Promise.all(
    Object.keys(DOMAINS).map(async (domain) => [domain, await modelFor(key, domain, body)]),
  );
  return (memory.models = Object.fromEntries(found));
}

/** The models behind this website as { carriers: { id, status, error }, … }. Nobody has to choose them: they are found, or trained. */
export function findModels(key) {
  memory.looking ??= look(key).finally(() => (memory.looking = null));
  return memory.looking;
}

/** Lets the next look try again where training failed. */
export function forgetFailures() {
  memory.models = Object.fromEntries(Object.entries(memory.models).filter(([, model]) => model.status !== "failed"));
}
