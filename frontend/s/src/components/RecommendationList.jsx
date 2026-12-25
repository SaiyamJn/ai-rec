"use client";

import { useRef, useState } from "react";
import { matchPercent } from "@/format";
import { ResultsMap } from "@/scenes";

/** Why an item is in the list: what was asked for, met or not, then what else speaks for it. */
function Facts({ facts }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
      {facts.map(({ name, label, value, unit, ok, count }) => (
        <li key={name} className={ok === undefined ? "" : `font-bold ${ok ? "text-cyan-800" : "text-rose-700"}`}>
          {ok !== undefined && (ok ? "✓ " : "✗ ")}
          {label}: {typeof value === "number" ? value.toLocaleString() : value}
          {unit && (unit === "%" ? "%" : ` ${unit}`)}
          {count !== undefined && ` (${count} rating${count === 1 ? "" : "s"})`}
        </li>
      ))}
    </ul>
  );
}

/** Ranked results with how well each one matches and why. The first `first` are shown until the rest is asked for. */
export default function RecommendationList({ items, first = items.length, active = null, onActive, listRef }) {
  const [all, setAll] = useState(false);
  const shown = all ? items : items.slice(0, first);
  return (
    <div className="space-y-2 font-third">
      <ol ref={listRef} className="space-y-2" aria-label="Recommendations">
        {shown.map(({ item_id, title, score, matches_all, facts }, i) => (
          <li
            key={item_id}
            onPointerEnter={() => onActive?.(i)}
            onPointerLeave={() => onActive?.(null)}
            className={`flex gap-3 px-4 py-3 border rounded-2xl transition-colors ${
              i === active ? "bg-rose-50 border-rose-300" : "bg-white border-slate-200"
            }`}
          >
            <span className="w-7 h-7 bg-slate-900 rounded-xl flex items-center justify-center text-white font-bold text-xs shrink-0">
              {i + 1}
            </span>
            <div className="flex-1 min-w-0 space-y-2">
              <p className="flex justify-between gap-3 text-sm font-bold text-slate-900">
                <span className="min-w-0 break-words">{title}</span>
                {score != null && <span className="whitespace-nowrap">{matchPercent(score)} match</span>}
              </p>
              {score != null && (
                <span className="block h-1.5 rounded-full bg-slate-100 overflow-hidden">
                  <span
                    className={`block h-full rounded-full ${matches_all === false ? "bg-slate-400" : "bg-rose-600"}`}
                    style={{ width: `${score * 100}%` }}
                  />
                </span>
              )}
              <Facts facts={facts} />
            </div>
          </li>
        ))}
      </ol>
      {items.length > first && (
        <button
          type="button"
          aria-expanded={all}
          onClick={() => setAll(!all)}
          className="text-sm font-bold text-cyan-800 underline underline-offset-4 cursor-pointer"
        >
          {all ? `Show the best ${first}` : `Show all ${items.length}`}
        </button>
      )}
    </div>
  );
}

/** The results in 3D and as a list; pointing at one in either marks it in both, and a click in 3D goes to it. */
export function ResultsWithMap({ items }) {
  const [pointed, setPointed] = useState(null);
  const [picked, setPicked] = useState(null);
  const active = pointed ?? picked;
  const listRef = useRef(null);
  if (!items.length) {
    return (
      <p className="text-sm text-slate-600 font-third text-center py-6">
        No recommendations for this input. Try different values or fewer filters.
      </p>
    );
  }
  const pick = (i) => {
    setPicked(i);
    listRef.current.children[i].scrollIntoView({ block: "nearest", behavior: "smooth" });
  };
  return (
    <div className="space-y-4">
      <div className="h-[320px] sm:h-[400px] rounded-3xl overflow-hidden bg-gradient-to-br from-rose-50 via-white to-cyan-50">
        <ResultsMap items={items} active={active} onActive={setPointed} onPick={pick} className="h-full" />
      </div>
      <p className="text-sm text-slate-600 font-third">
        {items[0].score == null
          ? "The best ones are closest to the middle."
          : "The closer to the middle, the better the match."}
        {items.some((item) => item.matches_all === false) && " Grey ones do not meet everything you asked for."}
      </p>
      <RecommendationList items={items} active={active} onActive={setPointed} listRef={listRef} />
    </div>
  );
}
