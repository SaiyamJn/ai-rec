import express from "express";
import { eq } from "drizzle-orm";
import { z } from "zod";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";
import { appSchema } from "./apps.js";

const router = express.Router();

/** Lets a customer's server check its API key. */
router.get("/", (req, res) => {
  const { app_name, webhook_url } = req.registeredApp;
  res.json({ app_name, webhook_url });
});

/** Lets it say where its webhooks should go. */
router.patch("/", async (req, res) => {
  const parsed = appSchema.pick({ webhook_url: true }).safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: z.prettifyError(parsed.error) });
  const { id, app_name } = req.registeredApp;
  await db.update(apps).set(parsed.data).where(eq(apps.id, id));
  res.json({ app_name, ...parsed.data });
});

export default router;
