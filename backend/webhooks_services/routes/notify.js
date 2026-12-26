import express from "express";
import { and, eq, isNotNull, isNull, or } from "drizzle-orm";
import { z } from "zod";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";
import { deliver } from "../utils/webhook.js";

const router = express.Router();

const eventSchema = z.object({
  event: z.string().min(1),
  data: z.record(z.string(), z.unknown()),
  owner_id: z.number().int().nullish(),
});

/**
 * Sends an event of another AiREC service, such as "model_ready", to the apps with a webhook URL. An event with
 * an `owner_id` is about this user's data: only their apps get it, and apps from before apps had owners.
 */
router.post("/", async (req, res) => {
  const { owner_id, ...event } = eventSchema.parse(req.body);
  const allowed = owner_id == null ? undefined : or(eq(apps.owner_id, owner_id), isNull(apps.owner_id));
  const targets = await db
    .select()
    .from(apps)
    .where(and(isNotNull(apps.webhook_url), allowed));
  res.status(202).json({ apps: targets.length });
  targets.forEach((app) => deliver(app, event));
});

export default router;
