"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Loader2, Sparkles } from "lucide-react";
import { catalogue, useAdvice } from "@/lib/airec";
import { meets, pinned, reasonFor } from "@/lib/ask";
import { book, desk, has, keyOf, order, palletsFor, priceOf, reserve, travel } from "@/lib/desk";
import { capital, money, MODES, SHOW } from "@/lib/show";
import { SHELVES } from "@/lib/stock";
import { useValue } from "@/lib/store";
import Offer from "./Offer";
import { Empty, Problem, TextButton } from "./ui";

const MOST = 8;
const LIMIT = 50; // AiREC names no more than this at once

/** What can be done with an item that was recommended for something: { label, run }. */
const ACTIONS = {
  book: ({ trip }, row) => ({ label: `Book for ${money(priceOf(row, trip.kg))}`, run: () => book(trip, row) }),
  travel({ trip }, row) {
    const on = trip.lane === row.lane_id;
    return { label: on ? "Your way" : "Go this way", on, Icon: on ? Check : null, run: () => travel(row) };
  },
  reserve: ({ trip }, row) => ({
    label: `Reserve for ${money(palletsFor(trip.kg) * row.storage_cost_per_pallet)}`,
    run: () => reserve(trip, row),
  }),
  order: ({ restock }, row) => ({
    label: `Order ${restock.units} for ${money(SHELVES[restock.sku].cost * restock.units)}`,
    run: () => order(restock, row),
  }),
};

/**
 * Recommendations for an ask. They need nobody to ask for them: when the ask changes, they do too. What no longer fits
 * goes at once, before the new answer is there.
 */
export default function Advice({
  ask,
  n = 4,
  wide = false,
  none = "Nothing suits this. Try something else.",
  children,
}) {
  const { log } = useValue(desk);
  const rows = useValue(catalogue)?.[ask.domain];
  const [all, setAll] = useState(false);
  const { domain, liked } = ask;
  const isHidden = (name) => has(log, "hide", domain, name);
  const hidden = log.filter((entry) => entry.domain === domain && entry.did === "hide").length;
  const { items, stale, error, loading, status, again } = useAdvice(ask, Math.min(MOST + hidden, LIMIT));

  const first = pinned(ask, rows);
  const offers = [
    ...(first ? [{ row: first, reason: reasonFor(liked) }] : []),
    ...items
      .filter(({ title, matches_all }) => title !== liked?.name && !isHidden(title) && !(ask.strict && !matches_all))
      .map((item) => ({ item, row: rows?.get(item.title) }))
      .filter(({ row }) => row && (!stale || meets(row, ask.body.filters))),
  ];
  const shown = all ? offers : offers.slice(0, n);
  const learning = status === "training";
  const empty = !offers.length && !error && !learning;

  return (
    <section aria-label={ask.title} className="@container space-y-3">
      <div className="flex items-start gap-3">
        <h2 className="flex-1 min-w-0 font-main text-lg font-bold tracking-tight text-balance text-neutral-900">
          {ask.title}
        </h2>
        <span
          className="mt-1 inline-flex items-center gap-1 shrink-0 text-xs font-bold text-rose-700"
          title="Recommended by AiREC"
        >
          {loading && !error ? (
            <Loader2 className="w-4 h-4 animate-spin" aria-label="Updating" />
          ) : (
            <Sparkles className="w-4 h-4" aria-hidden />
          )}
          AiREC
        </span>
      </div>

      {ask.why.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Based on">
          <AnimatePresence initial={false} mode="popLayout">
            {ask.why.map((text) => (
              <motion.li
                key={text}
                layout="position"
                initial={{ opacity: 0, scale: 0.85 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.85 }}
                className="rounded-full bg-cyan-50 border border-cyan-200 px-2.5 py-1 text-xs font-bold text-cyan-900"
              >
                {text}
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}
      {children}

      {error && (
        <div className="space-y-2">
          <Problem>{error}</Problem>
          <TextButton onClick={again}>Try again</TextButton>
        </div>
      )}
      {learning && (
        <Empty>
          <p>
            AiREC is learning the {rows?.size.toLocaleString("en-US")} {SHOW[domain].title.toLowerCase()} of this
            platform. Recommendations appear here in a moment.
          </p>
        </Empty>
      )}
      {rows && empty && !loading && <Empty>{none}</Empty>}

      <ul className={`grid items-start gap-2.5 ${wide ? "@xl:grid-cols-2" : ""}`}>
        {empty &&
          loading &&
          Array.from({ length: n }, (_, i) => (
            <li key={i} aria-hidden className="h-36 rounded-2xl bg-slate-100 animate-pulse" />
          ))}
        <AnimatePresence initial={false} mode="popLayout">
          {shown.map(({ row, item, reason }) => (
            <Offer
              key={keyOf(domain, row)}
              {...{ domain, row, item, reason, log }}
              headline={ask.does === "travel" && `${capital(MODES[row.mode].by)}, ${row.service_level}`}
              action={ACTIONS[ask.does]?.(ask, row)}
            />
          ))}
        </AnimatePresence>
      </ul>
      {offers.length > n && (
        <TextButton aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? "Show fewer" : "Show more"}
        </TextButton>
      )}
    </section>
  );
}
