import express from "express";
import { isNotNull } from "drizzle-orm";
import { z } from "zod";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";
import { deliver } from "../utils/webhook.js";

const router = express.Router();

const eventSchema = z.object({ event: z.string().min(1), data: z.record(z.string(), z.unknown()) });

/** Sends an event of another AiREC service, such as "model_ready", to every app that has a webhook URL. */
router.post("/", async (req, res) => {
  const event = eventSchema.parse(req.body);
  const targets = await db.select().from(apps).where(isNotNull(apps.webhook_url));
  res.status(202).json({ apps: targets.length });
  targets.forEach((app) => deliver(app, event));
});

export default router;
