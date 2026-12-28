"use client";

import { ArrowLeftRight, X } from "lucide-react";
import Advice from "@/components/Advice";
import { Choices, PageTitle, Panel, Select, TextButton } from "@/components/ui";
import { GOODS, lanesFor, loadOf, PRIORITIES, storageFor } from "@/lib/ask";
import { CITIES } from "@/lib/cities";
import { desk, setTrip, travelAnyWay } from "@/lib/desk";
import { capital, MODES, weight } from "@/lib/show";
import { SHELVES } from "@/lib/stock";
import { useValue } from "@/lib/store";

const LIGHTEST = 10;
const HEAVIEST = 20_000;

const City = ({ label, value, onChange }) => (
  <Select label={label} value={value} onChange={(e) => onChange(e.target.value)}>
    {Object.keys(CITIES).map((city) => (
      <option key={city}>{city}</option>
    ))}
  </Select>
);

/** Two digits are exact enough: 1,234 kg becomes 1,200 kg. */
const rounded = (kg) => Number(kg.toPrecision(2));

/** A slider on which every step is the same share heavier, from a parcel to a full container. */
const Weight = ({ kg, onChange }) => (
  <label className="block">
    <span className="flex flex-wrap items-baseline justify-between gap-x-3 mb-1.5">
      <span className="text-sm font-bold text-slate-800">
        Weight: <output>{weight(kg)}</output>
      </span>
      <span className="text-xs text-slate-600">{loadOf(kg).label}</span>
    </span>
    <input
      type="range"
      min={Math.log10(LIGHTEST)}
      max={Math.log10(HEAVIEST)}
      step={0.01}
      value={Math.log10(kg)}
      aria-valuetext={weight(kg)}
      onChange={(e) => onChange(rounded(10 ** Number(e.target.value)))}
      className="block w-full h-6 accent-rose-700 cursor-pointer"
    />
  </label>
);

export default function Ship() {
  const { trip, log, orders } = useValue(desk);
  const { from, to, goods, kg, priority, by } = trip;
  const order = orders.find(({ id }) => id === trip.order);
  return (
    <>
      <PageTitle title="Send a shipment">Change anything here, and the recommendations follow by themselves.</PageTitle>
      <Panel className="max-lg:order-3">
        <div className="space-y-5">
          {order && (
            <p className="rounded-2xl bg-cyan-50 border border-cyan-200 px-4 py-3 text-sm font-bold text-cyan-900">
              This brings your {order.units} of {SHELVES[order.sku].name} from {order.supplier}.
            </p>
          )}
          <div className="flex items-end gap-2">
            <City label="From" value={from} onChange={(city) => setTrip({ from: city })} />
            <button
              type="button"
              aria-label="Swap the cities"
              onClick={() => setTrip({ from: to, to: from })}
              className="grid place-items-center w-11 h-11 mb-0.5 shrink-0 rounded-2xl text-slate-600 hover:bg-slate-100 hover:rotate-180 transition-all duration-300 cursor-pointer"
            >
              <ArrowLeftRight className="w-5 h-5" />
            </button>
            <City label="To" value={to} onChange={(city) => setTrip({ to: city })} />
          </div>
          <Choices label="Goods" options={GOODS} current={goods} onChange={(id) => setTrip({ goods: id })} />
          <Weight kg={kg} onChange={(value) => setTrip({ kg: value })} />
          <Choices
            label="What matters most"
            options={PRIORITIES}
            current={priority}
            onChange={(id) => setTrip({ priority: id })}
          />
        </div>
      </Panel>
      <Panel className="max-lg:order-5">
        <Advice
          wide
          ask={lanesFor(trip, log)}
          none={`No direct lane from ${from} to ${to}. The carriers get it there all the same.`}
        >
          {by && (
            <TextButton onClick={travelAnyWay} className="inline-flex items-center gap-1">
              {capital(MODES[by].by)} only <X className="w-4 h-4" />
            </TextButton>
          )}
        </Advice>
      </Panel>
      <Panel className="max-lg:order-5">
        <Advice wide ask={storageFor(trip, log)} />
      </Panel>
    </>
  );
}
