import { callAirec } from "@/lib/server";

export const dynamic = "force-dynamic";

/** The AiREC calls this website makes for its pages. */
const GET_PATH = /^models(\/\d+(\/(choices|examples))?)?$/;
const POST_PATH = /^(recommend|agent|events\/(click|skip|rating|dwell))$/;

const MAX_UPLOAD_BYTES = 51 * 1024 * 1024; // AiREC takes 50 MB

const pathOf = async (params) => (await params).path.join("/");
const answer = (status, error) => Response.json({ ok: false, status, body: { error } }, { status });

export async function GET(request, { params }) {
  const path = await pathOf(params);
  if (!GET_PATH.test(path)) return answer(404, "Not found");
  return Response.json(await callAirec(`/api/${path}${new URL(request.url).search}`));
}

export async function POST(request, { params }) {
  const path = await pathOf(params);
  const type = request.headers.get("content-type") || "";
  if (path === "models" && type.startsWith("multipart/form-data")) {
    const size = Number(request.headers.get("content-length"));
    if (!size || size > MAX_UPLOAD_BYTES) return answer(413, "The files are too large. The most is 50 MB together.");
    return Response.json(await callAirec("/api/models", { form: { type, body: await request.arrayBuffer() } }));
  }
  if (!POST_PATH.test(path)) return answer(404, "Not found");
  return Response.json(await callAirec(`/api/${path}`, { json: await request.json() }));
}
