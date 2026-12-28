"use client";

import { useRouter } from "next/navigation";
import { calls, catalogue } from "@/lib/airec";
import { carriersFor, pinned } from "@/lib/ask";
import { useNow } from "@/lib/clock";
import { desk, pointed, setBrowse, setRestock, setTrip } from "@/lib/desk";
import { SHOW } from "@/lib/show";
import { progress, SHELVES, unitsOf } from "@/lib/stock";
import { useValue } from "@/lib/store";
import Globe from "./Globe";
import Scene from "./Scene";
import Shelves from "./Shelves";

/** The column that says in which city something is. */
const CITY_COLUMN = { carriers: "cities_served", lanes: "dest_city", warehouses: "city", suppliers: "city" };

const TURN_MS = 7000; // how long the overview stays with one shipment

const lightUp = (cities, look) => Object.fromEntries(cities.map((city) => [city, look]));

function StockView() {
  const { restock, orders, shipments } = useValue(desk);
  const now = useNow();
  const stock = Object.fromEntries(Object.keys(SHELVES).map((sku) => [sku, unitsOf(sku, orders, shipments, now)]));
  return <Shelves stock={stock} chosen={restock.sku} onChoose={(sku) => setRestock({ sku })} />;
}

/** The shipments on their way, one after the other, or the place of what is pointed at. */
function OverviewView() {
  const router = useRouter();
  const { shipments } = useValue(desk);
  const point = useValue(pointed);
  const now = useNow();
  const routes = shipments
    .map((shipment) => ({ ...shipment, progress: progress(shipment, now) }))
    .filter((shipment) => shipment.progress < 1);
  const { from, to } = routes[Math.floor(now / TURN_MS) % routes.length] || {};
  const focus = point?.cities || (from ? [from, to] : []);
  return (
    <Globe
      focus={focus}
      looks={lightUp(focus, "lit")}
      routes={routes}
      onCity={(city) => {
        setTrip({ to: city });
        router.push("/ship");
      }}
    />
  );
}

/** The trip being planned, the way that the carrier pointed at goes, or else the one that is recommended first. */
function TripView() {
  const { trip, log } = useValue(desk);
  const point = useValue(pointed);
  const rows = useValue(catalogue);
  const latest = useValue(calls).find(({ path, domain, ok }) => path === "recommend" && domain === "carriers" && ok);
  const best = pinned(carriersFor(trip, log), rows?.carriers) || rows?.carriers.get(latest?.found[0]?.title);
  const mode = point?.mode || trip.by || best?.mode || "sea";
  const { from, to } = trip;
  return (
    <Globe
      focus={[from, to]}
      looks={{ [from]: "from", [to]: "to" }}
      routes={[{ id: `${from} ${to}`, from, to, mode }]}
      onCity={(city) => setTrip({ to: city })}
    />
  );
}

/** Where the item is that is pointed at, or that was opened last, in this part of the directory. */
function DirectoryView() {
  const { browse, log } = useValue(desk);
  const { domain, filters } = browse;
  const point = useValue(pointed);
  const rows = useValue(catalogue)?.[domain];
  const last = log.find((entry) => entry.domain === domain && entry.did !== "hide");
  const row = rows?.get(last?.name);
  const column = CITY_COLUMN[domain];
  const { cities, mode } = point || {
    cities: row ? SHOW[domain].cities(row) : filters[column] ? [filters[column]] : [],
    mode: row?.mode,
  };
  const lane = domain === "lanes" && cities.length === 2;
  return (
    <Globe
      focus={cities}
      looks={lightUp(cities, "lit")}
      routes={lane ? [{ id: cities.join(), from: cities[0], to: cities[1], mode }] : []}
      onCity={column && ((city) => setBrowse({ filters: { ...filters, [column]: city } }))}
    />
  );
}

const Turning = () => <Globe focus={[]} />;

const VIEWS = { "/": OverviewView, "/ship": TripView, "/stock": StockView, "/directory": DirectoryView };

/** What the 3D side shows on each page. */
export default function View({ path }) {
  const Current = VIEWS[path] || Turning;
  return (
    <Scene
      label="A 3D view. Everything in it can also be done on the page."
      fit={path === "/stock" ? [6.7, 5.7] : [6, 6]}
    >
      <Current />
    </Scene>
  );
}
