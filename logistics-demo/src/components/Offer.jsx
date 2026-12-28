"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { Bookmark, ThumbsDown } from "lucide-react";
import { has, hide, keyOf, open, pointed, toggleSave } from "@/lib/desk";
import { percent, SHOW } from "@/lib/show";
import { Button } from "./ui";

const FEW = 3;

/** The icon of an item, in a ring that is filled as far as it matches. */
function Match({ score, Icon }) {
  return (
    <span className="self-start grid justify-items-center gap-1 w-11 shrink-0">
      <span className="relative grid place-items-center w-11 h-11">
        <svg viewBox="0 0 44 44" className="absolute inset-0 -rotate-90" aria-hidden>
          <circle cx="22" cy="22" r="20" fill="none" strokeWidth="3" className="stroke-slate-200" />
          {score != null && (
            <motion.circle
              cx="22"
              cy="22"
              r="20"
              fill="none"
              strokeWidth="3"
              strokeLinecap="round"
              stroke="url(#match)"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: score }}
              transition={{ duration: 0.6 }}
            />
          )}
        </svg>
        <Icon className="w-5 h-5 text-slate-800" />
      </span>
      {score != null && (
        <span className="text-xs font-bold text-slate-900">
          {percent(score)}
          <span className="sr-only"> match</span>
        </span>
      )}
    </span>
  );
}

const Toggle = ({ label, on = false, Icon, onClick }) => (
  <button
    type="button"
    aria-label={label}
    title={label}
    aria-pressed={on}
    onClick={onClick}
    className={`relative z-10 grid place-items-center w-8 h-8 shrink-0 rounded-xl cursor-pointer transition-colors ${
      on ? "bg-rose-100 text-rose-700" : "text-slate-500 hover:bg-slate-100 hover:text-slate-900"
    }`}
  >
    <Icon className={`w-4 h-4 ${on ? "fill-current" : ""}`} />
  </button>
);

const Facts = ({ facts }) => (
  <dl className="grid grid-cols-3 gap-x-3 gap-y-2">
    {facts.map(([label, value]) => (
      <div key={label} className={String(value).length > 22 ? "col-span-3" : "min-w-0"}>
        <dt className="text-xs text-slate-500">{label}</dt>
        <dd className="text-xs font-bold text-slate-900 break-words">{value}</dd>
      </div>
    ))}
  </dl>
);

/**
 * One item of the catalogue. `item` is what AiREC said about it and `reason` why it comes first, if it was recommended.
 * `headline` replaces its name. Opening, saving and hiding it all count for the next recommendations.
 */
export default function Offer({ domain, row, item, reason, headline, action, log }) {
  const [opened, setOpened] = useState(false);
  const { icon, name, line, facts, cities } = SHOW[domain];
  const all = Object.entries(facts(row));
  const missed = item?.facts?.filter((fact) => fact.ok === false) || [];
  const point = () => pointed.set({ cities: cities(row), mode: row.mode });
  const leave = () => pointed.set(null);

  const toggle = () => {
    if (!opened) open(domain, row);
    setOpened(!opened);
  };

  return (
    <motion.li
      layout="position"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, transition: { duration: 0.12 } }}
      onPointerEnter={point}
      onPointerLeave={leave}
      onFocus={point}
      onBlur={leave}
      className={`relative flex gap-3 rounded-2xl border bg-white p-3.5 transition-[border-color,box-shadow] hover:border-cyan-400 hover:shadow-md ${
        reason ? "border-rose-300" : "border-slate-200"
      }`}
    >
      <Match score={item?.score} Icon={icon(row)} />
      <div className="flex-1 min-w-0 space-y-2.5">
        <div className="flex items-start gap-1">
          <button
            type="button"
            aria-expanded={opened}
            onClick={toggle}
            className="flex-1 min-w-0 text-left cursor-pointer after:absolute after:inset-0 after:rounded-2xl"
          >
            {reason && <span className="block text-xs font-bold text-rose-700">{reason}</span>}
            <span className="block text-sm font-bold text-slate-950 break-words">{headline || name(row)}</span>
            {!headline && <span className="block text-xs text-slate-600">{line(row)}</span>}
          </button>
          <Toggle
            label="Save"
            Icon={Bookmark}
            on={has(log, "save", domain, keyOf(domain, row))}
            onClick={() => toggleSave(domain, row)}
          />
          <Toggle label="Not for me" Icon={ThumbsDown} onClick={() => hide(domain, row)} />
        </div>
        <Facts facts={opened ? all : all.slice(0, FEW)} />
        {missed.length > 0 && (
          <ul className="text-xs font-bold text-rose-700">
            {missed.map(({ name: column, label, value, unit = "" }) => (
              <li key={column}>
                ✗ {label}: {value} {unit}
              </li>
            ))}
          </ul>
        )}
        {action && (
          <Button
            small
            look={action.on ? "secondary" : "primary"}
            Icon={action.Icon}
            onClick={action.run}
            className="relative z-10"
          >
            {action.label}
          </Button>
        )}
      </div>
    </motion.li>
  );
}
