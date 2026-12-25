import { callAirec } from "@/lib/server";

export const dynamic = "force-dynamic";

/** The AiREC calls this website makes for its pages. */
const GET_PATH = /^models(\/\d+)?$/;
const POST_PATH = /^(recommend|events\/(click|skip|rating|dwell))$/;

const forward = async (params, allowed, json) => {
  const path = (await params).path.join("/");
  if (!allowed.test(path)) return Response.json({ error: "Not found" }, { status: 404 });
  return Response.json(await callAirec(`/api/${path}`, { json }));
};

export const GET = (request, { params }) => forward(params, GET_PATH);
export const POST = async (request, { params }) => forward(params, POST_PATH, await request.json());
