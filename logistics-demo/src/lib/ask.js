/**
 * Turns what the visitor does on this platform into requests to AiREC. Nobody fills in a form for a recommendation:
 * the shipment being planned, the product running low and the filters in the directory say what is needed, and
 * what the visitor booked, saved and opened says what they like.
 */
import {
  Apple,
  BadgeCheck,
  Clock,
  Cpu,
  FlaskConical,
  Package,
  Pill,
  Scale,
  ShieldCheck,
  Snowflake,
  Tag,
  Zap,
} from "lucide-react";
import { HOME } from "./cities";
import { capital, list, MODES, readable, SHOW, weight } from "./show";
import { goodsOf, kgOf, lowest, SHELVES } from "./stock";

/** What can be shipped, and what that asks of a carrier and a warehouse. */
export const GOODS = {
  general: { label: "General", Icon: Package },
  electronics: { label: "Electronics", Icon: Cpu, why: "Tracked all the way", tracked: true },
  fresh: { label: "Fresh food", Icon: Apple, why: "Kept cold", zone: "chilled" },
  frozen: { label: "Frozen food", Icon: Snowflake, why: "Kept frozen", zone: "frozen" },
  medicine: { label: "Medicine", Icon: Pill, why: "Cooled and tracked", zone: "chilled", tracked: true },
  chemicals: { label: "Chemicals", Icon: FlaskConical, why: "Allowed to handle hazardous goods", hazardous: true },
};

/** What can matter most for a shipment. A plain number asks AiREC for values close to it: 0 days is as fast as possible. */
export const PRIORITIES = {
  balanced: { label: "Balance", Icon: Scale },
  cheapest: {
    label: "Price",
    Icon: Tag,
    why: "Low price first",
    carriers: { cost_per_kg: 0, cost_per_shipment_base: 0 },
    lanes: { avg_cost_per_shipment: 0 },
    warehouses: { storage_cost_per_pallet: 0 },
  },
  fastest: {
    label: "Speed",
    Icon: Zap,
    why: "Fastest first",
    carriers: { avg_transit_days: 0 },
    lanes: { transit_days_typical: 0 },
    warehouses: { lead_time_days_receipt: 0 },
  },
  reliable: {
    label: "On time",
    Icon: Clock,
    why: "Most reliable first",
    carriers: { on_time_pct_typical: 100, reliability_score: 100 },
    lanes: { on_time_pct_typical: 100 },
  },
};

/** The same for buying stock. */
export const BUYING = {
  balanced: { label: "Balance", Icon: Scale },
  fastest: { label: "Speed", Icon: Zap, why: "Shortest lead time first", filters: { lead_time_days: 0 } },
  quality: { label: "Quality", Icon: BadgeCheck, why: "Best quality first", filters: { quality_score: 100 } },
  safest: { label: "Low risk", Icon: ShieldCheck, why: "Low risk only", filters: { risk_rating: "low" } },
};

const SHARED = ["LTL", "LCL", "ULD"];

/** The kinds of space that make sense, by weight. */
const LOADS = [
  { upTo: 70, label: "Goes as a parcel, or along with other goods", space: ["parcel", ...SHARED] },
  { upTo: 3000, label: "Shares a truck, container or plane", space: SHARED },
  { upTo: Infinity, label: "Fills a truck or container", space: ["FTL", "FCL", "ULD"] },
];
export const loadOf = (kg) => LOADS.find(({ upTo }) => kg <= upTo);

/** How much each thing says about what somebody likes. What they did since makes it count less. */
const SAYS = { open: 1, save: 3, pick: 3, book: 4, praise: 5, hide: -20 };
const FADES = 0.8;
const DID = {
  open: "You looked at this",
  save: "You saved this",
  pick: "You picked this",
  book: "You chose this before",
  praise: "You rated this highly",
};

/** What the visitor seems to like best in one part of the catalogue: { name, label, did }. Undefined when nothing says so. */
function favourite(log, domain) {
  const liked = new Map();
  log
    .filter((entry) => entry.domain === domain)
    .forEach(({ name, label, did }, age) => {
      const before = liked.get(name) || { did, points: 0 };
      liked.set(name, {
        name,
        label,
        did: SAYS[did] > SAYS[before.did] ? did : before.did,
        points: before.points + SAYS[did] * FADES ** age,
      });
    });
  const [best] = [...liked.values()].sort((a, b) => b.points - a.points);
  return best?.points > 0 ? best : undefined;
}

/** Why something is recommended first. */
export const reasonFor = ({ did }) => DID[did];

/** One request: what to ask AiREC about one part of the catalogue, and in words what that is based on. */
function ask(domain, title, { filters = {}, why = [], liked, similarTo = liked?.name, ...rest }) {
  const wanted = Object.entries(filters).filter(([, value]) => value != null && value !== "");
  return {
    domain,
    title,
    why: [...why, liked && `Like ${liked.label}`].filter(Boolean),
    liked,
    body: {
      ...(wanted.length > 0 && { filters: Object.fromEntries(wanted) }),
      ...(similarTo && { item_title: similarTo }),
    },
    ...rest,
  };
}

/** Who could carry this shipment. */
export function carriersFor(trip, log, title = `Carriers from ${trip.from} to ${trip.to}`) {
  const goods = GOODS[trip.goods];
  const priority = PRIORITIES[trip.priority];
  return ask("carriers", title, {
    filters: {
      cities_served: [trip.from, trip.to],
      capacity_type: loadOf(trip.kg).space,
      mode: trip.by,
      temperature_controlled: goods.zone && "Y",
      tracking_available: goods.tracked && "Y",
      hazardous_capable: goods.hazardous && "Y",
      ...priority.carriers,
    },
    why: [`Room for ${weight(trip.kg)}`, goods.why, trip.by && capital(MODES[trip.by].by), priority.why],
    liked: favourite(log, "carriers"),
    does: "book",
    trip,
  });
}

/** The ways to get there. A way to somewhere else is no use, so only what meets everything is shown. */
export function lanesFor(trip, log) {
  const priority = PRIORITIES[trip.priority];
  return ask("lanes", `Ways from ${trip.from} to ${trip.to}`, {
    filters: { origin_city: trip.from, dest_city: trip.to, ...priority.lanes },
    why: [priority.why],
    liked: favourite(log, "lanes"),
    does: "travel",
    strict: true,
    trip,
  });
}

/** Where to keep a shipment once it has arrived. */
export function storageFor(trip, log, title = `Storage in ${trip.to}`) {
  const goods = GOODS[trip.goods];
  const priority = PRIORITIES[trip.priority];
  return ask("warehouses", title, {
    filters: {
      city: trip.to,
      temperature_zone: goods.zone || "ambient",
      hazmat_capable: goods.hazardous && "Y",
      ...priority.warehouses,
    },
    why: [
      goods.zone && `${capital(goods.zone)} storage`,
      goods.hazardous && goods.why,
      priority.warehouses && priority.why,
    ],
    liked: favourite(log, "warehouses"),
    does: "reserve",
    trip,
  });
}

/** Who sells this product, in this amount. */
export function suppliersFor(restock, log, title = `Suppliers for ${SHELVES[restock.sku].name}`) {
  const { category } = SHELVES[restock.sku];
  const wish = BUYING[restock.priority];
  return ask("suppliers", title, {
    filters: { category, min_order_qty: { max: restock.units }, ...wish.filters },
    why: [`Sells ${category}`, `Takes orders of ${restock.units}`, wish.why],
    liked: favourite(log, "suppliers"),
    does: "order",
    restock,
  });
}

/** What could replace a product, or a material it is made from. */
export const insteadOf = (domain, name, label) => ask(domain, `Instead of ${label}`, { similarTo: name });

/** What fits the filters in the directory, and what was opened there. */
export function browsing(domain, filters, log) {
  const { title, facets } = SHOW[domain];
  const set = Object.entries(filters).filter(([, value]) => value);
  const liked = favourite(log, domain);
  const why = set.map(([column, value]) => `${facets[column]}: ${readable(value)}`);
  return ask(domain, `${title} for you`, {
    filters: Object.fromEntries(set),
    why: why.length || liked ? why : ["Best overall, until you look around"],
    liked,
  });
}

/** The visitor's favourite, when it meets the filters: AiREC names what is like it, and not the favourite itself. */
export function pinned({ liked, body }, rows) {
  const row = liked && rows?.get(liked.name);
  return row && meets(row, body.filters) ? row : undefined;
}

/** What the visitor could do next, going by everything they did so far. The most pressing comes first. */
export function nextSteps({ log, orders, shipments, stays, trip }, now) {
  const steps = [];
  const waiting = orders.find((order) => !order.shipment && order.city !== HOME);
  if (waiting)
    steps.push(carriersFor(pickUp(waiting), log, `Bring your ${SHELVES[waiting.sku].name} from ${waiting.city}`));

  const away = shipments.find((s) => s.to !== HOME && !stays.some((stay) => stay.shipment === s.id));
  if (away) {
    steps.push(storageFor({ ...away, priority: "balanced" }, log, `Store your shipment in ${away.to}`));
  }

  const low = lowest(orders, shipments, now);
  if (low) {
    const restock = { sku: low, units: 100, priority: "balanced" };
    steps.push(suppliersFor(restock, log, `Order more: ${SHELVES[low].name}`));
  }

  const covered = (domain) => steps.some((step) => step.domain === domain);
  const latest = log.find(({ did, domain }) => did !== "hide" && !covered(domain));
  const liked = latest && favourite(log, latest.domain);
  if (liked) steps.push(ask(latest.domain, `More like ${liked.label}`, { liked }));

  if (!covered("carriers")) steps.push(carriersFor(trip, log, `Your next shipment: ${trip.from} to ${trip.to}`));
  return steps.slice(0, 3);
}

/** The trip that brings an order from its supplier to the shelves. */
export const pickUp = (order) => ({
  from: order.city,
  to: HOME,
  goods: goodsOf(order.sku),
  kg: kgOf(order.sku, order.units),
  priority: "balanced",
  by: null,
  order: order.id,
});

/** Columns that hold several values. */
const LISTS = ["cities_served", "capabilities", "certifications"];

/** Whether a row of the catalogue meets these filters, which are written the way AiREC takes them. */
export const meets = (row, filters = {}) =>
  Object.entries(filters).every(([column, wanted]) => {
    if (typeof wanted === "number") return true; // the closer the better, so nothing misses it
    if (LISTS.includes(column)) return [wanted].flat().every((value) => list(row[column]).includes(value));
    if (Array.isArray(wanted)) return wanted.includes(row[column]);
    if (typeof wanted === "object") {
      return row[column] >= (wanted.min ?? -Infinity) && row[column] <= (wanted.max ?? Infinity);
    }
    return String(row[column]) === String(wanted);
  });
