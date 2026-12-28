"use client";

import { usePathname } from "next/navigation";
import { browsing, carriersFor, nextSteps, suppliersFor } from "@/lib/ask";
import { useNow } from "@/lib/clock";
import { desk } from "@/lib/desk";
import { useValue } from "@/lib/store";
import Stage from "@/scene/Stage";
import Advice from "./Advice";
import { Panel } from "./ui";

/** What to recommend on each page, going by what the visitor is doing there. */
const ASKS = {
  "/": (state, now) => nextSteps(state, now),
  "/ship": ({ trip, log }) => [carriersFor(trip, log)],
  "/stock": ({ restock, log }) => [suppliersFor(restock, log)],
  "/directory": ({ browse, log }) => [browsing(browse.domain, browse.filters, log)],
};

/** The column beside every page: a 3D view of what is going on, and the recommendations for it. */
export default function Side() {
  const path = usePathname();
  const state = useValue(desk);
  const now = useNow();
  const asks = ASKS[path]?.(state, now);
  if (!asks) return null;
  return (
    <div className="max-lg:contents lg:sticky lg:top-6 lg:flex lg:flex-col lg:gap-4 lg:h-[calc(100vh-3rem)]">
      <Stage path={path} className="max-lg:order-2 shrink-0 h-[280px] lg:h-[clamp(220px,34vh,340px)]" />
      <Panel className="max-lg:order-4 lg:min-h-0 lg:overflow-y-auto lg:overscroll-contain [scrollbar-width:thin] [scrollbar-color:var(--color-slate-300)_transparent] space-y-7">
        {asks.map((ask) => (
          <Advice key={`${path} ${ask.domain}`} ask={ask} n={asks.length > 1 ? 2 : 4} />
        ))}
      </Panel>
    </div>
  );
}
