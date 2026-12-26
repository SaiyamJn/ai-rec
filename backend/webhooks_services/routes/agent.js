import crypto from "crypto";
import express from "express";
import { z } from "zod";
import { mlPost, readyModel, sendMlError } from "../utils/mlBackend.js";
import { announce, countRequest } from "../utils/served.js";

const router = express.Router();

const messageSchema = z.object({
  project_id: z.coerce.number().int().positive(),
  message: z.string().trim().min(1).max(2000),
  session_id: z.union([z.string().trim().min(1).max(100), z.number()]).nullish(),
  n: z.number().int().min(1).max(50).default(10),
  correlation_id: z.union([z.string(), z.number()]).nullish(),
});

/**
 * A request in plain words, about any model. The answer has a `session_id`: sent along with the next message, that
 * one can build on this one ("only the cheaper ones"). `status` is "clarify" when `answer_text` asks something back.
 */
router.post("/", async (req, res) => {
  const parsed = messageSchema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: z.prettifyError(parsed.error) });
  const { project_id, message, n, correlation_id } = parsed.data;
  const session_id = String(parsed.data.session_id ?? crypto.randomUUID());
  const app = req.registeredApp;

  let answer;
  try {
    const model = await readyModel(app, project_id);
    if (!model) return res.status(404).json({ error: "Model not found or not ready" });
    // An app picks its own session ids, so they only count within the app.
    const said = await mlPost(`/project/${project_id}/chat`, { message, n, session_id: `${app.id}/${session_id}` });
    answer = { success: true, app_name: app.app_name, model_type: model.model_type, ...said, session_id };
  } catch (err) {
    return sendMlError(res, err, "The agent could not answer");
  }

  res.json(answer);
  countRequest(app);
  if (answer.recommendations.length) announce(req, answer, { project_id, session_id, correlation_id });
});

export default router;
