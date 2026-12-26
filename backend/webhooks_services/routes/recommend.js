import express from "express";
import { eq, sql } from "drizzle-orm";
import { z } from "zod";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";
import { emitEvent } from "../kafka/producer.js";
import { cacheGetOrSet } from "../utils/cache.js";
import { mlGet, modelsFor, sendMlError } from "../utils/mlBackend.js";
import { deliver } from "../utils/webhook.js";

const router = express.Router();

const MAX_RESULTS = 50;
export const RESERVED = ["item_title", "user_id", "n"]; // sent to the ML backend next to the filters

const id = z.union([z.string(), z.number()]).nullish();
const value = z.union([z.string(), z.number()]);
const range = z.strictObject({ min: z.number().optional(), max: z.number().optional() });
const recommendBodySchema = z.object({
  project_id: z.coerce.number().int().positive(),
  item_title: z.string().trim().min(1).nullish(),
  user_id: id,
  filters: z
    .record(z.string(), z.union([value, z.array(value).min(1).max(50), range]))
    .refine((filters) => !RESERVED.some((name) => name in filters), `Filters cannot be named ${RESERVED.join(", ")}`)
    .optional(),
  n: z.number().int().min(1).max(MAX_RESULTS).default(10),
  session_id: id,
  correlation_id: id,
});

function fetchRecommendations({ project_id, item_title, user_id, filters = {}, n }) {
  const params = { n };
  for (const [name, wanted] of Object.entries(filters)) {
    params[name] = typeof wanted === "object" ? JSON.stringify(wanted) : wanted; // lists and ranges travel as JSON
  }
  if (item_title) params.item_title = item_title;
  if (user_id != null) params.user_id = user_id;
  return mlGet(`/project/${project_id}/recommendations`, params);
}

router.post("/", async (req, res) => {
  const parsed = recommendBodySchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: z.prettifyError(parsed.error) });
  }
  const { project_id, item_title, user_id, filters, n, session_id, correlation_id } = parsed.data;
  const query = { project_id, item_title, user_id, filters, n };
  const app = req.registeredApp;

  let data;
  try {
    const usable = (await modelsFor(app)).some((m) => m.id === project_id && m.status === "ready");
    if (!usable) return res.status(404).json({ error: "Model not found or not ready" });
    data = await cacheGetOrSet(query, () => fetchRecommendations(query));
  } catch (err) {
    return sendMlError(res, err, "Failed to get recommendations");
  }

  const recommendations = data.recommendations || [];
  const payload = { success: true, app_name: app.app_name, model_type: data.model_type, recommendations };
  res.json(payload);

  // Bookkeeping after the response: none of it may fail the caller's request.
  db.update(apps)
    .set({ request_count: sql`${apps.request_count} + 1` })
    .where(eq(apps.id, app.id))
    .catch((err) => console.error("Counting the request failed:", err.message));

  emitEvent({
    event_type: "recommendation_served",
    api_route: req.originalUrl,
    project_id,
    user_id,
    app_name: app.app_name,
    _raw_api_key: app.api_key,
    session_id: session_id ?? req.get("x-session-id"),
    correlation_id: correlation_id ?? req.get("x-correlation-id"),
    recommendation_count: recommendations.length,
    recommendations_preview: recommendations.slice(0, 5).map((r) => ({
      item_id: r.item_id ?? null,
      title: r.title ?? r.value ?? null,
      score: r.score ?? null,
    })),
  });

  if (app.webhook_url) deliver(app, { event: "recommendations", project_id, correlation_id, ...payload });
});

export default router;
