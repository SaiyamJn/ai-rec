import crypto from "node:crypto";
import { addDelivery, snapshot } from "@/lib/inbox";
import { apiKey } from "@/lib/server";

const MAX_BYTES = 1_000_000;
const SLOW_MS = 12_000; // AiREC stops waiting after 10 seconds

export const dynamic = "force-dynamic";

/** Whether AiREC sent this: only AiREC and this website know the API key the signature is made with. */
function isSigned(raw, signature) {
  const key = apiKey();
  if (!key) return false;
  const expected = Buffer.from(`sha256=${crypto.createHmac("sha256", key).update(raw).digest("hex")}`);
  const given = Buffer.from(signature || "");
  return given.length === expected.length && crypto.timingSafeEqual(given, expected);
}

/** The website's webhook address: AiREC posts here. */
export async function POST(request) {
  const raw = await request.text();
  if (raw.length > MAX_BYTES) return Response.json({ error: "Payload too large" }, { status: 413 });

  let body = raw;
  let status = isSigned(raw, request.headers.get("x-airec-signature")) ? 200 : 401;
  try {
    body = JSON.parse(raw);
  } catch {
    status = 400;
  }

  const { mode } = snapshot();
  if (status === 200 && mode === "error") status = 500;
  const slow = status === 200 && mode === "slow";
  addDelivery({ body, size: Buffer.byteLength(raw), answer: slow ? "slow" : status });

  if (slow) await new Promise((resolve) => setTimeout(resolve, SLOW_MS));
  return Response.json({ received: status === 200 }, { status });
}
