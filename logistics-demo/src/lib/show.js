/** How everything in the catalogue is shown. */
import { Boxes, Cog, Factory, Plane, Ship, Shuffle, Snowflake, TrainFront, Truck, Warehouse } from "lucide-react";

export const MODES = {
  road: { label: "Road", by: "by road", Icon: Truck },
  rail: { label: "Rail", by: "by rail", Icon: TrainFront },
  sea: { label: "Sea", by: "by sea", Icon: Ship },
  air: { label: "Air", by: "by air", Icon: Plane },
  multimodal: { label: "Mixed", by: "by several ways", Icon: Shuffle },
};

const SPACE = {
  parcel: "Parcel",
  LTL: "Part of a truck",
  FTL: "Full truck",
  LCL: "Part of a container",
  FCL: "Full container",
  ULD: "Air container",
};

export const capital = (text) => {
  const plain = String(text).replaceAll("_", " ");
  return plain.charAt(0).toUpperCase() + plain.slice(1).toLowerCase();
};
/** Words like "semi-auto" get a capital; names and codes stay as they are. */
export const readable = (value) => (/^[a-z]/.test(value) ? capital(value) : value);
/** The values in a cell that holds several: "Delhi|Mumbai". */
export const list = (cell) =>
  String(cell ?? "")
    .split("|")
    .filter(Boolean);
export const money = (amount) =>
  `$${amount.toLocaleString("en-US", amount < 100 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumFractionDigits: 0 })}`;
export const days = (n) => `${n.toLocaleString("en-US", { maximumFractionDigits: 1 })} ${n === 1 ? "day" : "days"}`;
export const weight = (kg) =>
  kg < 1000 ? `${Math.round(kg)} kg` : `${(kg / 1000).toLocaleString("en-US", { maximumFractionDigits: 1 })} t`;
/** "97%". Only a perfect score shows as 100%. */
export const percent = (share) => `${share < 1 ? Math.min(Math.round(share * 100), 99) : 100}%`;
const yes = (flag) => (flag === "Y" ? "Yes" : "No");

/** "PLASTIC-PELLETS-0907" -> "Plastic pellets", "COBALT-FILTER-0001" -> "Cobalt filter". */
const fromCode = (code) => capital(code.split("-").slice(0, -1).join(" "));

/**
 * Per part of the catalogue: its title, what one row is called and looks like, the `cities` it touches, its `facts` with
 * the three that matter most first, and the `facets` people can filter by.
 */
export const SHOW = {
  carriers: {
    title: "Carriers",
    Icon: Truck,
    icon: (r) => MODES[r.mode].Icon,
    name: (r) => r.carrier_name,
    line: (r) => `${MODES[r.mode].label}, ${r.service_level}`,
    cities: (r) => list(r.cities_served),
    facts: (r) => ({
      Transit: days(r.avg_transit_days),
      "On time": `${r.on_time_pct_typical}%`,
      "Per kg": money(r.cost_per_kg),
      "Per booking": money(r.cost_per_shipment_base),
      Space: SPACE[r.capacity_type],
      Cooling: yes(r.temperature_controlled),
      "Hazardous goods": yes(r.hazardous_capable),
      Tracking: yes(r.tracking_available),
      Goes: list(r.cities_served).join(", "),
    }),
    facets: { mode: "Mode", cities_served: "City", service_level: "Service" },
  },
  lanes: {
    title: "Lanes",
    Icon: Shuffle,
    icon: (r) => MODES[r.mode].Icon,
    name: (r) => `${r.origin_city} to ${r.dest_city} ${MODES[r.mode].by}`,
    line: (r) => capital(r.service_level),
    cities: (r) => [r.origin_city, r.dest_city],
    facts: (r) => ({
      Transit: days(r.transit_days_typical),
      "On time": `${r.on_time_pct_typical}%`,
      Price: money(r.avg_cost_per_shipment),
      Distance: `${r.distance_km.toLocaleString("en-US")} km`,
      Customs: yes(r.customs_required),
      Code: r.lane_id,
    }),
    facets: { origin_city: "From", dest_city: "To", mode: "Mode" },
  },
  warehouses: {
    title: "Warehouses",
    Icon: Warehouse,
    icon: (r) => (r.temperature_zone === "ambient" ? Warehouse : Snowflake),
    name: (r) => `${r.location}, ${r.city}`,
    line: (r) => `${capital(r.temperature_zone)}, ${r.automation_level}`,
    cities: (r) => [r.city],
    facts: (r) => ({
      "Per pallet": money(r.storage_cost_per_pallet),
      "Takes in": days(r.lead_time_days_receipt),
      "Sends out": days(r.lead_time_days_ship),
      Room: `${r.capacity_pallets.toLocaleString("en-US")} pallets`,
      "Hazardous goods": yes(r.hazmat_capable),
      Does: list(r.capabilities).join(", "),
      Code: r.warehouse_id,
    }),
    facets: { city: "City", temperature_zone: "Temperature", automation_level: "Automation" },
  },
  suppliers: {
    title: "Suppliers",
    Icon: Factory,
    icon: () => Factory,
    name: (r) => r.supplier_name,
    line: (r) => `${capital(r.category)}, ${r.city}`,
    cities: (r) => [r.city],
    facts: (r) => ({
      "Lead time": days(r.lead_time_days),
      Quality: `${r.quality_score} of 100`,
      "Smallest order": `${r.min_order_qty} units`,
      Reliability: `${r.reliability_score} of 100`,
      Risk: capital(r.risk_rating),
      Payment: r.payment_terms,
    }),
    facets: { category: "Sells", city: "City", risk_rating: "Risk" },
  },
  materials: {
    title: "Materials",
    Icon: Boxes,
    icon: () => Boxes,
    name: (r) => fromCode(r.material_id),
    line: (r) => `${r.spec_grade}, ${r.material_id}`,
    cities: (r) => [r.city],
    facts: (r) => ({
      Price: `${money(r.price_per_unit)} per ${r.unit}`,
      "Lead time": days(r.lead_time_days),
      "Smallest order": `${r.min_order_qty} ${r.unit}`,
      "Keeps for": days(r.shelf_life_days),
      Kind: capital(r.category),
      "Comes from": r.city,
    }),
    facets: { material_type: "Type", form: "Form", spec_grade: "Grade" },
  },
  products: {
    title: "Products",
    Icon: Cog,
    icon: () => Cog,
    name: (r) => fromCode(r.sku_id),
    line: (r) => `${capital(r.category)}, ${r.sku_id}`,
    cities: (r) => [r.city],
    facts: (r) => ({
      Price: money(r.price),
      "Lead time": days(r.lead_time_days),
      Weight: `${r.weight_kg} kg`,
      "Smallest order": `${r.min_order_qty} ${r.unit}`,
      Demand:
        r.demand_volatility === "low"
          ? "Steady"
          : r.demand_volatility === "high"
            ? "Changes a lot"
            : "Changes a little",
      "Comes from": r.city,
    }),
    facets: { product: "Product", brand: "Brand", category: "Kind" },
  },
};
