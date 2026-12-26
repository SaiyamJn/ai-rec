import axios from "axios";

const FASTAPI_URL = (process.env.FASTAPI_URL || "http://localhost:8000").replace(/\/$/, "");
const TIMEOUT_MS = 30000;
const UPLOAD_TIMEOUT_MS = 120000;
const internalKey = () => (process.env.BACK2_INTERNAL_KEY ? { "X-Internal-Key": process.env.BACK2_INTERNAL_KEY } : {});

/** Calls the ML backend as this service. */
export async function mlGet(path, params) {
  const res = await axios.get(`${FASTAPI_URL}${path}`, { params, headers: internalKey(), timeout: TIMEOUT_MS });
  return res.data;
}

export async function mlPost(path, body) {
  const res = await axios.post(`${FASTAPI_URL}${path}`, body, { headers: internalKey(), timeout: TIMEOUT_MS });
  return res.data;
}

/** Passes a request with files on to the ML backend, for the user who registered the app. */
export async function mlUpload(path, req) {
  const res = await axios.post(`${FASTAPI_URL}${path}`, req, {
    headers: {
      ...internalKey(),
      "X-Owner-Id": req.registeredApp.owner_id,
      "Content-Type": req.get("content-type"),
      "Content-Length": req.get("content-length"),
    },
    maxBodyLength: Infinity, // the route has checked the length
    maxRedirects: 0, // otherwise axios keeps the whole body in memory
    timeout: UPLOAD_TIMEOUT_MS,
  });
  return res.data;
}

/** The models an app may use: its owner's, the prebuilt ones, and for apps without an owner all trained ones. */
export const modelsFor = ({ owner_id }) => mlGet("/internal/models", owner_id == null ? {} : { owner_id });

/** The model with this id, if this app may use it and it is trained. */
export const readyModel = async (app, id) => (await modelsFor(app)).find((m) => m.id === id && m.status === "ready");

/** Turns a failed call into a response for the customer. */
export function sendMlError(res, err, message) {
  const status = err.response?.status;
  const details = err.response?.data?.detail || err.message;
  console.error(`${message}:`, status ?? "-", details);

  if (status === 404) {
    return res.status(404).json({ error: "Project not found or not ready", details });
  }
  if (status === 401 || status === 403) {
    // Our own credentials were refused: a server misconfiguration, not the caller's API key.
    console.error("The ML backend rejected this service. BACK2_INTERNAL_KEY must match backend/back2/.env.");
    return res.status(502).json({ error: "Recommendation service is misconfigured" });
  }
  return res.status(status || 502).json({ error: message, details });
}
