import crypto from "crypto";
import express from "express";
import { and, desc, eq, isNull, or } from "drizzle-orm";
import { z } from "zod";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";
import { deliver } from "../utils/webhook.js";

const router = express.Router();

export const appSchema = z.object({
  app_name: z.string().trim().min(1).max(100),
  // Empty until the app has a webhook: recommendations work without one.
  webhook_url: z
    .string()
    .trim()
    .transform((url) => url || null)
    .pipe(z.url({ protocol: /^https?$/ }).nullable())
    .nullable(),
});

const invalid = (res, error) => res.status(400).json({ error: z.prettifyError(error) });

// Apps from before accounts were linked have no owner. Like projects without one, every user sees them.
const visibleTo = (userId) => or(eq(apps.owner_id, userId), isNull(apps.owner_id));

router.param("id", async (req, res, next, id) => {
  const mine = /^\d{1,9}$/.test(id) && and(eq(apps.id, Number(id)), visibleTo(req.userId));
  const [app] = mine ? await db.select().from(apps).where(mine) : [];
  if (!app) return res.status(404).json({ error: "App not found" });
  req.managedApp = app;
  next();
});

router.get("/", async (req, res) => {
  res.json(await db.select().from(apps).where(visibleTo(req.userId)).orderBy(desc(apps.created_at)));
});

router.post("/register", async (req, res) => {
  const parsed = appSchema.partial({ webhook_url: true }).safeParse(req.body);
  if (!parsed.success) return invalid(res, parsed.error);
  const api_key = crypto.randomBytes(16).toString("hex");
  const [app] = await db
    .insert(apps)
    .values({ ...parsed.data, api_key, owner_id: req.userId })
    .returning();
  console.log("App registered:", app.app_name); // never log the key itself
  res.status(201).json(app);
});

/** Saving an app without an owner makes it the user's own, so that it can upload data. */
router.patch("/:id", async (req, res) => {
  const parsed = appSchema.partial().safeParse(req.body);
  if (!parsed.success) return invalid(res, parsed.error);
  const changed = { ...req.managedApp, ...parsed.data, owner_id: req.managedApp.owner_id ?? req.userId };
  const { id, app_name, webhook_url, owner_id } = changed;
  await db.update(apps).set({ app_name, webhook_url, owner_id }).where(eq(apps.id, id));
  res.json(changed);
});

router.delete("/:id", async (req, res) => {
  await db.delete(apps).where(eq(apps.id, req.managedApp.id));
  res.status(204).end();
});

/** Sends a sample webhook and tells what the app's server answered. */
router.post("/:id/test", async (req, res) => {
  const app = req.managedApp;
  if (!app.webhook_url) return res.status(400).json({ error: "This app has no webhook URL yet." });
  res.json(
    await deliver(app, { event: "test", app_name: app.app_name, message: "This is a test webhook from AiREC." }),
  );
});

export default router;
