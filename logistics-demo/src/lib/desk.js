"use client";

import { report } from "./airec";
import { carriersFor, meets, storageFor } from "./ask";
import { HOME } from "./cities";
import { DOMAINS } from "./domains";
import { newId } from "./id";
import { list, SHOW } from "./show";
import { DAY_MS, SHELVES } from "./stock";
import { createStore } from "./store";

const KG_PER_PALLET = 500;

/** Shipments that were on their way before the visitor came; `gone` is how far. */
const SAMPLE = [
  {
    carrier: "Istiva Maritime",
    mode: "sea",
    days: 13,
    from: "Rotterdam",
    to: HOME,
    goods: "general",
    kg: 1800,
    gone: 0.4,
  },
  {
    carrier: "Corery Air Express",
    mode: "air",
    days: 1.9,
    from: HOME,
    to: "New York",
    goods: "electronics",
    kg: 320,
    gone: 0.1,
  },
  {
    carrier: "Wexona Road Freight",
    mode: "road",
    days: 3.4,
    from: HOME,
    to: "Delhi",
    goods: "general",
    kg: 950,
    gone: 0.2,
  },
];

const fresh = () => ({
  visitor: newId(), // who this is to AiREC
  trip: { from: HOME, to: "Dubai", goods: "general", kg: 400, priority: "balanced", by: null },
  restock: { sku: "ORION-MOTOR-0556", units: 100, priority: "balanced" },
  browse: { domain: "carriers", filters: {} },
  shipments: SAMPLE.map(({ gone, ...rest }) => ({ id: newId(), at: Date.now() - gone * rest.days * DAY_MS, ...rest })),
  orders: [],
  stays: [],
  log: [], // what was opened, saved, booked, praised and hidden, newest first
});

/** Everything the visitor did on this platform. It stays in their browser. */
export const desk = createStore(fresh(), "cargo-desk");

/** What is under the pointer, as { cities, mode }, so that the globe can show where it is. */
export const pointed = createStore(null);

/** The short message at the bottom of the page: { id, text, undo }. */
export const toast = createStore(null);
const say = (text, undo) => toast.set({ id: newId(), text, undo });

export const startOver = () => desk.set(fresh());

const change = (part, fields) => desk.set((now) => ({ ...now, [part]: { ...now[part], ...fields } }));
const add = (part, entry) => desk.set((now) => ({ ...now, [part]: [entry, ...now[part]] }));

export const priceOf = (carrier, kg) => carrier.cost_per_shipment_base + carrier.cost_per_kg * kg;
export const palletsFor = (kg) => Math.ceil(kg / KG_PER_PALLET);
export const keyOf = (domain, row) => String(row[DOMAINS[domain].key]);

const same = (did, domain, name) => (entry) => entry.did === did && entry.domain === domain && entry.name === name;

/** Whether the visitor already did this with an item, like "save" or "hide". */
export const has = (log, did, domain, name) => log.some(same(did, domain, name));

const forget = (did, domain, name) =>
  desk.set((now) => ({ ...now, log: now.log.filter((entry) => !same(did, domain, name)(entry)) }));

const DONE = {
  open: "Looked at",
  save: "Saved",
  pick: "Picked",
  book: "Chose",
  praise: "Rated highly",
  hide: "Not interested in",
};

/** Remembers what the visitor did with an item, and tells AiREC. The next recommendations take it into account. */
function note(did, domain, row, details) {
  const name = keyOf(domain, row);
  const label = SHOW[domain].name(row);
  forget(did, domain, name);
  add("log", { did, domain, name, label });
  report(did === "hide" ? "skip" : "click", domain, row, `${DONE[did]} ${label}`, {
    user_id: desk.get().visitor,
    metadata: { action: did, ...details },
  });
}

export const open = (domain, row) => note("open", domain, row);

export function toggleSave(domain, row) {
  const name = keyOf(domain, row);
  if (has(desk.get().log, "save", domain, name)) return forget("save", domain, name);
  note("save", domain, row);
  say(`${SHOW[domain].name(row)} is saved. Recommendations now lean towards it.`);
}

export function hide(domain, row) {
  note("hide", domain, row);
  pointed.set(null); // it goes away from under the pointer
  say(`${SHOW[domain].name(row)} will not be recommended again.`, () => forget("hide", domain, keyOf(domain, row)));
}

/** Changes the shipment being planned. On another route, the way to go and the order it was for no longer hold. */
export function setTrip(fields) {
  const { from, to } = desk.get().trip;
  const turned = (fields.from === to && { to: from }) || (fields.to === from && { from: to });
  const moved = (fields.from || fields.to) && { by: null, lane: undefined, order: undefined };
  change("trip", { ...moved, ...turned, ...fields });
}
export const setRestock = (fields) => change("restock", fields);
export const setBrowse = (fields) => change("browse", fields);

export function book({ from, to, goods, kg, order }, carrier) {
  const { carrier_name, mode, avg_transit_days } = carrier;
  const id = newId();
  const shipment = { id, at: Date.now(), carrier: carrier_name, mode, days: avg_transit_days, from, to, goods, kg };
  desk.set((now) => ({
    ...now,
    shipments: [shipment, ...now.shipments],
    orders: now.orders.map((entry) => (entry.id === order ? { ...entry, shipment: id } : entry)),
    trip: { ...now.trip, order: now.trip.order === order ? undefined : now.trip.order },
  }));
  note("book", "carriers", carrier, { from, to, goods, kg });
  say(`Booked with ${carrier_name}. Follow it on the overview.`);
}

/** Chooses a way to go. */
export function travel(lane) {
  change("trip", { by: lane.mode, lane: lane.lane_id });
  note("book", "lanes", lane);
}
export const travelAnyWay = () => change("trip", { by: null, lane: undefined });

/** Reserves storage for a shipment, or for the one being planned. */
export function reserve({ id, goods, kg }, warehouse) {
  const pallets = palletsFor(kg);
  const name = SHOW.warehouses.name(warehouse);
  add("stays", { id: newId(), shipment: id, warehouse: warehouse.warehouse_id, name, goods, pallets });
  note("book", "warehouses", warehouse, { goods, pallets });
  say(`Reserved ${pallets} ${pallets === 1 ? "pallet" : "pallets"} at ${name}.`);
}

export function order({ sku, units }, supplier) {
  const { supplier_name, city } = supplier;
  add("orders", { id: newId(), at: Date.now(), sku, units, supplier: supplier_name, city });
  note("book", "suppliers", supplier, { sku, units });
  const next = city === HOME ? "They bring it themselves." : `It waits for a carrier in ${city}: see the overview.`;
  say(`Ordered ${units} from ${supplier_name}. ${next}`);
}

/** Rates a finished shipment from 1 to 5. Good carriers come back more often, bad ones not at all. */
export function rate({ id }, stars, carrier) {
  desk.set((now) => ({
    ...now,
    shipments: now.shipments.map((entry) => (entry.id === id ? { ...entry, stars } : entry)),
  }));
  const fields = { user_id: desk.get().visitor, rating_value: stars };
  report("rating", "carriers", carrier, `Gave ${carrier.carrier_name} ${stars} of 5`, fields);
  if (stars > 3) note("praise", "carriers", carrier);
  if (stars < 3) hide("carriers", carrier);
}

const LARGE_LOAD = { FTL: 8000, FCL: 8000 };
const GOODS_FOR = { ambient: "general", chilled: "fresh", frozen: "frozen" };

/** What to do with something from the directory: { label, href, start }. Undefined when there is nothing to do with it. */
const USES = {
  carriers: (row) => ({
    label: "Ship with them",
    href: "/ship",
    start() {
      const trip = { ...desk.get().trip, by: row.mode };
      const [from, to] = list(row.cities_served);
      const suits = { from, to, goods: "general", kg: LARGE_LOAD[row.capacity_type] || 50, by: row.mode };
      setTrip(meets(row, carriersFor(trip, []).body.filters) ? { by: row.mode } : suits);
    },
  }),
  lanes: (row) => ({
    label: "Go this way",
    href: "/ship",
    start: () => setTrip({ from: row.origin_city, to: row.dest_city, by: row.mode, lane: row.lane_id }),
  }),
  warehouses: (row) => ({
    label: "Ship there",
    href: "/ship",
    start() {
      const { trip } = desk.get();
      const suits = meets(row, storageFor({ ...trip, to: row.city }, []).body.filters);
      setTrip({ to: row.city, ...(!suits && { goods: GOODS_FOR[row.temperature_zone] }) });
    },
  }),
  suppliers(row) {
    const sku = Object.keys(SHELVES).find((key) => SHELVES[key].category === row.category);
    if (!sku) return undefined;
    return {
      label: "Order from them",
      href: "/stock",
      start: () =>
        setRestock({ sku, units: Math.max(desk.get().restock.units, row.min_order_qty), priority: "balanced" }),
    };
  },
};

export function purposeOf(domain, row) {
  const use = USES[domain]?.(row);
  return (
    use && {
      ...use,
      start() {
        note("pick", domain, row);
        use.start();
      },
    }
  );
}
