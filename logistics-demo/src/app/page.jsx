"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Clock, PackageCheck, Send, Star, TriangleAlert, Warehouse } from "lucide-react";
import { Button, Empty, PageTitle, Panel } from "@/components/ui";
import { catalogue } from "@/lib/airec";
import { GOODS, pickUp } from "@/lib/ask";
import { HOME } from "@/lib/cities";
import { useNow } from "@/lib/clock";
import { desk, pointed, rate, setTrip } from "@/lib/desk";
import { days, MODES, weight } from "@/lib/show";
import { isLow, progress, SHELVES, unitsOf } from "@/lib/stock";
import { useValue } from "@/lib/store";

const Tile = ({ href, label, value, Icon }) => (
  <Link
    href={href}
    className="group relative overflow-hidden rounded-3xl border border-slate-200 bg-white p-4 sm:p-5 shadow-sm hover:shadow-lg transition-shadow"
  >
    <span className="flex items-center justify-between gap-2 text-sm font-semibold text-slate-600">
      {label}
      <Icon className="w-5 h-5 shrink-0 text-rose-600 transition-transform duration-300 group-hover:scale-125 group-hover:-rotate-12" />
    </span>
    <span className="block mt-1 font-main text-3xl font-bold text-slate-900">{value}</span>
    <span className="absolute bottom-0 inset-x-0 h-1 bg-gradient-to-r from-rose-600 to-cyan-600 scale-x-0 group-hover:scale-x-100 transition-transform duration-500 origin-left" />
  </Link>
);

const Row = ({ Icon, title, text, children, ...props }) => (
  <li
    {...props}
    className="flex flex-wrap items-center gap-x-4 gap-y-3 py-4 border-t border-slate-100 first:border-0 first:pt-0 last:pb-0"
  >
    <span className="grid place-items-center w-10 h-10 shrink-0 rounded-2xl bg-slate-100">
      <Icon className="w-5 h-5 text-slate-700" />
    </span>
    <span className="flex-1 min-w-40">
      <span className="block text-sm font-bold text-slate-950">{title}</span>
      <span className="block text-xs text-slate-600">{text}</span>
    </span>
    {children}
  </li>
);

function Rating({ shipment }) {
  const carrier = useValue(catalogue)?.carriers.get(shipment.carrier);
  return (
    <span className="flex" role="group" aria-label={`Rate ${shipment.carrier}`}>
      {[1, 2, 3, 4, 5].map((stars) => (
        <button
          key={stars}
          type="button"
          aria-label={`${stars} of 5`}
          disabled={!carrier || Boolean(shipment.stars)}
          onClick={() => rate(shipment, stars, carrier)}
          className={`p-1 enabled:cursor-pointer enabled:hover:scale-125 transition-transform ${
            stars <= shipment.stars ? "text-amber-500" : "text-slate-300 enabled:hover:text-amber-500"
          }`}
        >
          <Star className="w-5 h-5 fill-current" />
        </button>
      ))}
    </span>
  );
}

function Shipment({ shipment, now }) {
  const { from, to, carrier, goods, kg, mode } = shipment;
  const done = progress(shipment, now);
  return (
    <Row
      Icon={MODES[mode].Icon}
      title={`${from} to ${to}`}
      text={`${carrier}, ${GOODS[goods].label.toLowerCase()}, ${weight(kg)}`}
      onPointerEnter={() => pointed.set({ cities: [from, to], mode })}
      onPointerLeave={() => pointed.set(null)}
    >
      {done < 1 ? (
        <span className="w-full sm:w-44 space-y-1.5">
          <span className="block h-1.5 rounded-full bg-slate-200 overflow-hidden">
            <span
              className="block h-full rounded-full bg-gradient-to-r from-rose-600 to-cyan-600 transition-[width] duration-1000 ease-linear"
              style={{ width: `${done * 100}%` }}
            />
          </span>
          <span className="block text-xs text-slate-600">
            {days(Math.max(Math.ceil((1 - done) * shipment.days), 1))} to go
          </span>
        </span>
      ) : (
        <span className="sm:text-right">
          <span className="block text-xs font-bold text-emerald-700">
            {shipment.stars ? "Rated" : "Arrived. How was it?"}
          </span>
          <Rating shipment={shipment} />
        </span>
      )}
    </Row>
  );
}

function Order({ order, shipments, now }) {
  const router = useRouter();
  const { sku, units, supplier, city } = order;
  const shipment = shipments.find((s) => s.id === order.shipment);
  const { units: left } = unitsOf(sku, [order], shipments, now);
  const arrived = left > SHELVES[sku].units;
  return (
    <Row Icon={arrived ? PackageCheck : Clock} title={`${units} of ${SHELVES[sku].name}`} text={`${supplier}, ${city}`}>
      {arrived || shipment || city === HOME ? (
        <span className={`text-xs font-bold ${arrived ? "text-emerald-700" : "text-slate-600"}`}>
          {arrived ? "In stock" : "On its way"}
        </span>
      ) : (
        <Button
          small
          onClick={() => {
            setTrip(pickUp(order));
            router.push("/ship");
          }}
        >
          Find a carrier
        </Button>
      )}
    </Row>
  );
}

export default function Overview() {
  const { shipments, orders, stays } = useValue(desk);
  const now = useNow();
  const moving = shipments.filter((shipment) => progress(shipment, now) < 1).length;
  const waiting = orders.filter((order) => !order.shipment && order.city !== HOME).length;
  const low = Object.keys(SHELVES).filter((sku) => isLow(unitsOf(sku, orders, shipments, now).units)).length;
  return (
    <>
      <PageTitle title="Overview">What is on its way, and what to do next. A day passes in six seconds here.</PageTitle>
      <div className="max-lg:order-3 grid grid-cols-2 xl:grid-cols-4 gap-3">
        <Tile href="#shipments" label="On the way" value={moving} Icon={Send} />
        <Tile href="#orders" label="To pick up" value={waiting} Icon={Clock} />
        <Tile href="/stock" label="Low on stock" value={low} Icon={TriangleAlert} />
        <Tile href={stays.length ? "#storage" : "/ship"} label="Storage" value={stays.length} Icon={Warehouse} />
      </div>
      <Panel id="shipments" title="Shipments" className="max-lg:order-5">
        <ul>
          {shipments.map((shipment) => (
            <Shipment key={shipment.id} shipment={shipment} now={now} />
          ))}
        </ul>
      </Panel>
      <Panel id="orders" title="Orders" className="max-lg:order-5">
        {orders.length > 0 ? (
          <ul>
            {orders.map((order) => (
              <Order key={order.id} order={order} shipments={shipments} now={now} />
            ))}
          </ul>
        ) : (
          <Empty>
            <p>Nothing is on order.</p>
          </Empty>
        )}
      </Panel>
      {stays.length > 0 && (
        <Panel id="storage" title="Storage" className="max-lg:order-5">
          <ul>
            {stays.map(({ id, name, warehouse, goods, pallets }) => (
              <Row
                key={id}
                Icon={Warehouse}
                title={name}
                text={`${warehouse}, ${GOODS[goods].label.toLowerCase()}, ${pallets} ${pallets === 1 ? "pallet" : "pallets"}`}
              />
            ))}
          </ul>
        </Panel>
      )}
    </>
  );
}
