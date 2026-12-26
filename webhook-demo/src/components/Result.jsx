import { itemName, matchPercent } from "@/lib/delivery";
import { plainNumber } from "@/lib/filters";

/** Why an item is in the list: what was asked for with a tick or a cross, then what else speaks for it. */
function Facts({ facts }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
      {facts.map(({ name, label, value, unit, ok, count }) => (
        <li key={name} className={ok === undefined ? "" : ok ? "font-bold text-cyan-800" : "font-bold text-rose-700"}>
          {ok !== undefined && (ok ? "✓ " : "✗ ")}
          {label}: {typeof value === "number" ? plainNumber(value) : value}
          {unit && (unit === "%" ? "%" : ` ${unit}`)}
          {count !== undefined && ` (${count} ${count === 1 ? "person" : "people"})`}
        </li>
      ))}
    </ul>
  );
}

/** A recommended item to click on: its place in the list, its name, how well it matches and why it is there. */
export default function Result({ item, rank, note, children, ...button }) {
  return (
    <button
      type="button"
      {...button}
      className="w-full flex items-center gap-3 px-4 py-3 text-left enabled:cursor-pointer"
    >
      <span className="w-5 text-sm font-bold text-slate-500">{rank}</span>
      <span className="flex-1 min-w-0 space-y-1.5">
        <span className="flex justify-between gap-3 text-sm font-bold text-slate-900">
          <span className="min-w-0 break-words">{itemName(item)}</span>
          {item.score != null && <span className="whitespace-nowrap">{matchPercent(item.score)} match</span>}
        </span>
        {item.score != null && (
          <span className="block h-1.5 rounded-full bg-slate-200 overflow-hidden">
            <span
              className="block h-full rounded-full bg-gradient-to-r from-rose-600 to-cyan-600"
              style={{ width: `${item.score * 100}%` }}
            />
          </span>
        )}
        <Facts facts={item.facts} />
        {note && <span className="block text-xs text-slate-600">{note}</span>}
      </span>
      {children}
    </button>
  );
}
