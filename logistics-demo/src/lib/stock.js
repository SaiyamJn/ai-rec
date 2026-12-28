/** This company's own stock, and how long things take. */
import { HOME } from "./cities";

/** One day passes in this many milliseconds, so that deliveries can be watched. */
export const DAY_MS = 6_000;

const FULL = 240;
const LOW = 60;

/** The products on the shelves in Mumbai: how many there were at the start, and what kind of supplier makes them. */
export const SHELVES = {
  "ZENITH-PUMP-0406": { name: "Zenith pump", units: 164, category: "components", kg: 3.6, cost: 15.66 },
  "KITE-CABLE-0384": { name: "Kite cable", units: 38, category: "electronics", kg: 7.9, cost: 84.72 },
  "NOVA-SENSOR-0646": { name: "Nova sensor", units: 212, category: "electronics", kg: 8.2, cost: 51.71 },
  "COBALT-FILTER-0550": { name: "Cobalt filter", units: 96, category: "plastics", kg: 1.8, cost: 65.56 },
  "ORION-MOTOR-0556": { name: "Orion motor", units: 21, category: "components", kg: 3.7, cost: 39.16 },
  "ASTRA-BEARING-0417": { name: "Astra bearing", units: 188, category: "metals", kg: 10.4, cost: 113.99 },
  "VERTEX-VALVE-0439": { name: "Vertex valve", units: 120, category: "metals", kg: 11.4, cost: 32.95 },
  "KITE-DRILL-0472": { name: "Kite drill", units: 74, category: "components", kg: 5.6, cost: 104.99 },
  "ZENITH-COMPRESSOR-0574": { name: "Zenith compressor", units: 52, category: "components", kg: 6.3, cost: 143.48 },
  "NOVA-GEARBOX-1045": { name: "Nova gearbox", units: 143, category: "metals", kg: 28.1, cost: 127.62 },
  "ORION-CABLE-0691": { name: "Orion cable", units: 230, category: "electronics", kg: 9.9, cost: 108.21 },
  "ASTRA-SENSOR-0566": { name: "Astra sensor", units: 109, category: "electronics", kg: 7.5, cost: 84.64 },
};

export const kgOf = (sku, units) => Math.round(SHELVES[sku].kg * units);
export const goodsOf = (sku) => (SHELVES[sku].category === "electronics" ? "electronics" : "general");

/** How far a shipment is: 0 when it leaves, 1 when it is there. */
export const progress = ({ at, days }, now) => Math.min(Math.max((now - at) / (days * DAY_MS), 0), 1);

/** Whether an order is in stock: suppliers in the same city bring it themselves within a day. */
const isIn = (order, shipments, now) => {
  if (order.city === HOME) return now - order.at >= DAY_MS;
  const shipment = shipments.find((s) => s.id === order.shipment);
  return Boolean(shipment) && progress(shipment, now) === 1;
};

/** How many units of a product there are now, and how many are on order. */
export function unitsOf(sku, orders, shipments, now) {
  const mine = orders.filter((order) => order.sku === sku);
  const sum = (some) => some.reduce((total, order) => total + order.units, 0);
  const coming = mine.filter((order) => !isIn(order, shipments, now));
  return { units: SHELVES[sku].units + sum(mine) - sum(coming), coming: sum(coming) };
}

export const isLow = (units) => units < LOW;
/** How full a shelf looks, from 0 to 1. */
export const fullness = (units) => Math.min(units / FULL, 1);

/** The product that needs an order most, if one is low and nothing is on its way. */
export function lowest(orders, shipments, now) {
  const [worst] = Object.keys(SHELVES)
    .map((sku) => ({ sku, ...unitsOf(sku, orders, shipments, now) }))
    .filter(({ units, coming }) => isLow(units) && !coming)
    .sort((a, b) => a.units - b.units);
  return worst?.sku;
}
