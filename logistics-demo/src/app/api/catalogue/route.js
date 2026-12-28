import { DOMAINS } from "@/lib/domains";
import { rowsOf } from "@/lib/server";

export const dynamic = "force-static";

/** Everything this platform offers: carriers, lanes, warehouses, suppliers, materials and products. */
export const GET = () =>
  Response.json(Object.fromEntries(Object.keys(DOMAINS).map((domain) => [domain, rowsOf(domain)])));
