import express from "express";
import { z } from "zod";
import { mlGet, mlUpload, modelsFor, sendMlError } from "../utils/mlBackend.js";
import { RESERVED } from "./recommend.js";

const router = express.Router();

const MAX_CHOICES = 200;
const MAX_UPLOAD_MB = 50;
const firstOf = (values) => values.slice(0, MAX_CHOICES);
const idSchema = z.coerce.number().int().positive();

/** `better` says which end of a number is good: "low", "high" or null. An item has one value of a choice, several of a list. */
const toFilter = ({ name, label, unit, column_type, values, numeric_range, better }) =>
  column_type === "numeric"
    ? { name, label, unit, type: "number", min: numeric_range.min, max: numeric_range.max, better }
    : {
        name,
        label,
        type: column_type === "list" ? "list" : "choice",
        values: firstOf(values),
        total: values.length,
      };

/** What a request to this model can contain: `items`, `users` and `filters`, each capped at MAX_CHOICES values. */
async function loadInputs({ id, model_type }) {
  if (model_type === "collaborative") {
    const users = await mlGet(`/project/${id}/users`);
    return { items: [], users: firstOf(users).map((u) => u.id), filters: [] };
  }
  if (model_type === "content") {
    const { target_values } = await mlGet(`/project/${id}/target-values`);
    return { items: firstOf(target_values), users: [], filters: [] };
  }
  const { target_values, feature_columns } = await mlGet(`/project/${id}/context-options`);
  return {
    items: firstOf(target_values),
    users: [],
    filters: feature_columns.filter((c) => !RESERVED.includes(c.name)).map(toFilter),
  };
}

/** The model with the id in the address, if this app may use it. Answers 404 otherwise. */
async function findModel(req, res) {
  const id = idSchema.safeParse(req.params.id);
  const model = id.success && (await modelsFor(req.registeredApp)).find((m) => m.id === id.data);
  if (!model) res.status(404).json({ error: "Model not found" });
  return model;
}

router.get("/", async (req, res) => {
  try {
    res.json((await modelsFor(req.registeredApp)).filter((m) => m.status === "ready"));
  } catch (err) {
    sendMlError(res, err, "Failed to list models");
  }
});

/** Trains a model on the customer's own CSV files. `GET /:id` and the model_ready webhook tell when it is done. */
router.post("/", async (req, res) => {
  if (req.registeredApp.owner_id == null) {
    return res.status(403).json({
      error:
        "This app was registered before apps had owners, so AiREC cannot tell whose data this is. On AiREC's Webhooks page, click Change URL for this app and save. Then upload again.",
    });
  }
  if (!req.is("multipart/form-data")) return res.status(415).json({ error: "Send the files as multipart/form-data." });
  const size = Number(req.get("content-length"));
  if (!size) return res.status(411).json({ error: "The request needs a Content-Length header." });
  if (size > MAX_UPLOAD_MB * 1024 * 1024) {
    return res.status(413).json({ error: `The files are too large. The most is ${MAX_UPLOAD_MB} MB together.` });
  }
  try {
    const { id, project_name, model_type } = await mlUpload("/create-project/", req);
    res.status(202).json({ id, name: project_name, model_type, status: "training" });
  } catch (err) {
    sendMlError(res, err, "Failed to create the model");
  }
});

router.get("/:id", async (req, res) => {
  try {
    const model = await findModel(req, res);
    if (!model) return;
    res.json({ ...model, ...(model.status === "ready" && (await loadInputs(model))) });
  } catch (err) {
    sendMlError(res, err, "Failed to load the model's options");
  }
});

/** Items to ask similar ones for, or people in a model that recommends to people, whose name contains `search`. */
router.get("/:id/choices", async (req, res) => {
  const search = String(req.query.search ?? "");
  try {
    const model = await findModel(req, res);
    if (!model) return;
    const found =
      model.model_type === "collaborative"
        ? (await mlGet(`/project/${model.id}/users`, { search })).map((u) => u.id)
        : (await mlGet(`/project/${model.id}/target-values`, { search })).target_values;
    res.json(firstOf(found));
  } catch (err) {
    sendMlError(res, err, "Failed to search the model");
  }
});

/** What someone can ask the agent about this model: a sentence, and examples that have an answer. */
router.get("/:id/examples", async (req, res) => {
  try {
    const model = await findModel(req, res);
    if (model) res.json(await mlGet(`/project/${model.id}/chat`));
  } catch (err) {
    sendMlError(res, err, "Failed to load examples");
  }
});

export default router;
