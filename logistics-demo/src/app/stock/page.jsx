"use client";

import { useState } from "react";
import Advice from "@/components/Advice";
import { Choices, PageTitle, Panel } from "@/components/ui";
import { catalogue } from "@/lib/airec";
import { BUYING, insteadOf } from "@/lib/ask";
import { HOME } from "@/lib/cities";
import { useNow } from "@/lib/clock";
import { desk, setRestock } from "@/lib/desk";
import { list, SHOW } from "@/lib/show";
import { fullness, isLow, SHELVES, unitsOf } from "@/lib/stock";
import { useValue } from "@/lib/store";

const AMOUNTS = [25, 50, 100, 250, 500];

const Shelf = ({ name, units, coming, chosen, onChoose }) => (
  <button
    type="button"
    aria-pressed={chosen}
    onClick={onChoose}
    className={`rounded-2xl border p-3.5 text-left space-y-2 cursor-pointer transition-[border-color,box-shadow] hover:border-cyan-400 hover:shadow-md ${
      chosen ? "border-rose-400 bg-rose-50/60 ring-1 ring-rose-400" : "border-slate-200 bg-white"
    }`}
  >
    <span className="block text-sm font-bold text-slate-950 truncate">{name}</span>
    <span className="block h-1.5 rounded-full bg-slate-200 overflow-hidden">
      <span
        className={`block h-full rounded-full transition-[width] duration-700 ${isLow(units) ? "bg-rose-600" : "bg-cyan-700"}`}
        style={{ width: `${fullness(units) * 100}%` }}
      />
    </span>
    <span className="flex items-baseline justify-between gap-2">
      <span className="font-main text-lg font-bold text-slate-950">{units}</span>
      <span className={`text-xs font-bold ${isLow(units) && !coming ? "text-rose-700" : "text-slate-600"}`}>
        {coming ? `${coming} on order` : isLow(units) && "Running low"}
      </span>
    </span>
  </button>
);

export default function Stock() {
  const { restock, orders, shipments } = useValue(desk);
  const rows = useValue(catalogue);
  const now = useNow();
  const [picked, setPicked] = useState(null);

  const { sku, units, priority } = restock;
  const { name } = SHELVES[sku];
  const parts = list(rows?.products.get(sku)?.material_ids)
    .map((id) => rows.materials.get(id))
    .filter(Boolean);
  const part = parts.find((row) => row.material_id === picked) || parts[0];
  const amounts = AMOUNTS.includes(units) ? AMOUNTS : [...AMOUNTS, units].sort((a, b) => a - b);

  return (
    <>
      <PageTitle title={`Stock in ${HOME}`}>Choose a product, and suppliers for it come up by themselves.</PageTitle>
      <Panel className="max-lg:order-3">
        <div className="@container space-y-5">
          <div className="grid grid-cols-2 @xl:grid-cols-4 gap-2.5">
            {Object.entries(SHELVES).map(([id, shelf]) => (
              <Shelf
                key={id}
                name={shelf.name}
                {...unitsOf(id, orders, shipments, now)}
                chosen={id === sku}
                onChoose={() => setRestock({ sku: id })}
              />
            ))}
          </div>
          <div className="grid gap-5 @xl:grid-cols-2">
            <Choices
              label="How many"
              options={Object.fromEntries(amounts.map((amount) => [amount, { label: amount }]))}
              current={String(units)}
              onChange={(amount) => setRestock({ units: Number(amount) })}
            />
            <Choices
              label="What matters most"
              options={BUYING}
              current={priority}
              onChange={(id) => setRestock({ priority: id })}
            />
          </div>
        </div>
      </Panel>
      <Panel className="max-lg:order-5">
        <Advice key={sku} wide n={2} ask={insteadOf("products", sku, name)} />
      </Panel>
      {part && (
        <Panel className="max-lg:order-5">
          <div className="space-y-5">
            <Choices
              label={`${name} is made from`}
              options={Object.fromEntries(
                parts.map((row) => [row.material_id, { label: `${SHOW.materials.name(row)}, ${row.spec_grade}` }]),
              )}
              current={part.material_id}
              onChange={setPicked}
            />
            <Advice
              key={part.material_id}
              wide
              n={2}
              ask={insteadOf("materials", part.material_id, SHOW.materials.name(part).toLowerCase())}
            />
          </div>
        </Panel>
      )}
    </>
  );
}
