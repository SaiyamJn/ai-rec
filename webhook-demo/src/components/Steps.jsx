"use client";

import { motion } from "framer-motion";
import { Database, Gift, MessageCircleQuestion, Package, Store } from "lucide-react";

export const STEPS = [
  { id: "app", label: "Your app", Icon: Store },
  { id: "kind", label: "Data", Icon: Database },
  { id: "ask", label: "Ask", Icon: MessageCircleQuestion },
  { id: "results", label: "Results", Icon: Gift },
  { id: "webhooks", label: "Webhooks", Icon: Package },
];

/** `open` says which steps can be visited; `counts` puts a number on a step. */
export default function Steps({ step, open, counts, onStep }) {
  return (
    <nav aria-label="Steps">
      <ol className="flex gap-1 p-1.5 rounded-3xl bg-white border border-slate-200 shadow-sm">
        {STEPS.map(({ id, label, Icon }) => {
          const current = id === step;
          return (
            <li key={id} className="flex-1 min-w-0">
              <button
                type="button"
                aria-current={current ? "step" : undefined}
                disabled={!open[id]}
                onClick={() => onStep(id)}
                className={`relative w-full flex flex-col items-center gap-1 px-1 py-2.5 rounded-2xl text-xs font-bold cursor-pointer disabled:cursor-not-allowed ${
                  current ? "text-white" : open[id] ? "text-slate-700 hover:bg-slate-100" : "text-slate-500"
                }`}
              >
                {current && (
                  <motion.span
                    layoutId="step"
                    className="absolute inset-0 rounded-2xl bg-gradient-to-r from-rose-600 to-cyan-950"
                  />
                )}
                <Icon className="relative w-5 h-5" />
                <span className="relative">{label}</span>
                {counts[id] > 0 && (
                  <span className="absolute top-0.5 right-0 sm:right-2 min-w-5 px-1 rounded-full bg-cyan-700 ring-2 ring-white text-white text-center leading-5">
                    {counts[id]}
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
