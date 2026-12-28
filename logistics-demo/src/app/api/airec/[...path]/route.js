import { callAirec } from "@/lib/server";

export const dynamic = "force-dynamic";

/** The AiREC calls this website makes for its pages. */
const PATH = /^(recommend|events\/(click|skip|rating))$/;

export async function POST(request, { params }) {
  const path = (await params).path.join("/");
  if (!PATH.test(path)) return Response.json({ ok: false, status: 404, body: { error: "Not found" } }, { status: 404 });
  return Response.json(await callAirec(`/api/${path}`, { json: await request.json() }));
}
