import { eq, sql } from "drizzle-orm";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";
import { emitEvent } from "../kafka/producer.js";
import { deliver } from "./webhook.js";

// Bookkeeping for after the response: none of it may fail the caller's request.

export function countRequest(app) {
  db.update(apps)
    .set({ request_count: sql`${apps.request_count} + 1` })
    .where(eq(apps.id, app.id))
    .catch((err) => console.error("Counting the request failed:", err.message));
}

/** Logs the recommendations an app got and sends the same answer to its webhook. */
export function announce(req, answer, { project_id, user_id, session_id, correlation_id }) {
  const app = req.registeredApp;
  emitEvent({
    event_type: "recommendation_served",
    api_route: req.originalUrl,
    project_id,
    user_id,
    app_name: app.app_name,
    _raw_api_key: app.api_key,
    session_id: session_id ?? req.get("x-session-id"),
    correlation_id: correlation_id ?? req.get("x-correlation-id"),
    recommendation_count: answer.recommendations.length,
    recommendations_preview: answer.recommendations.slice(0, 5).map((r) => ({
      item_id: r.item_id ?? null,
      title: r.title ?? r.value ?? null,
      score: r.score ?? null,
    })),
  });

  if (app.webhook_url) deliver(app, { event: "recommendations", project_id, correlation_id, ...answer });
}
