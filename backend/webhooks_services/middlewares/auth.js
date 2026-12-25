import { eq } from "drizzle-orm";
import jwt from "jsonwebtoken";
import { db } from "../db/index.js";
import { apps } from "../db/schema.js";

/** For customers' servers: requires a valid x-api-key header and attaches the app it belongs to as req.registeredApp. */
export async function requireApiKey(req, res, next) {
  const apiKey = req.get("x-api-key");
  if (!apiKey) return res.status(401).json({ error: "Missing API key" });
  const [app] = await db.select().from(apps).where(eq(apps.api_key, apiKey)).limit(1);
  if (!app) return res.status(403).json({ error: "Invalid API key" });
  req.registeredApp = app;
  next();
}

/** For the dashboard: requires the token the auth service gives to a signed-in user, and sets req.userId. */
export function requireUser(req, res, next) {
  const secret = process.env.JWT_SECRET;
  if (!secret) {
    return res.status(500).json({ error: "The webhooks service has no JWT_SECRET. Give it the same value as the auth service." });
  }
  try {
    const token = (req.get("authorization") || "").replace(/^Bearer /, "");
    req.userId = jwt.verify(token, secret, { algorithms: ["HS256"] }).id;
    next();
  } catch {
    res.status(401).json({ error: "Sign in to manage your apps." });
  }
}

/** For AiREC's other services: requires the key they share. */
export function requireInternalKey(req, res, next) {
  const key = process.env.BACK2_INTERNAL_KEY;
  if (key && req.get("x-internal-key") === key) return next();
  res.status(401).json({ error: "Invalid internal key" });
}
