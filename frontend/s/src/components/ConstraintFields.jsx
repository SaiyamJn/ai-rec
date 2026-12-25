"use client";

import { X } from "lucide-react";
import SearchableSelect from "@/components/SearchableSelect";
import { Input, Select } from "@/components/ui";

const LIMITS = { max: "At most", min: "At least", about: "About" };
const USUAL_LIMIT = { low: "max", high: "min" };

/** What to ask the model for: { column: text, [texts], number, { min } or { max } }, without what is still empty. */
export function toContext(value) {
  const context = {};
  for (const [name, chosen] of Object.entries(value)) {
    const { limit, amount } = chosen;
    if (!limit) {
      if (chosen.length) context[name] = chosen;
    } else if (amount !== "") {
      context[name] = limit === "about" ? Number(amount) : { [limit]: Number(amount) };
    }
  }
  return context;
}

const startOf = ({ column_type, better }) => {
  if (column_type === "numeric") return { limit: USUAL_LIMIT[better] || "about", amount: "" };
  return column_type === "list" ? [] : "";
};
const nameOf = ({ label, unit }) => (unit ? `${label} (${unit})` : label);

function NumberField({ column, value, onChange }) {
  const { min, max } = column.numeric_range;
  return (
    <div className="grid grid-cols-[130px_1fr] gap-2">
      <Select
        aria-label={`${nameOf(column)}: kind of limit`}
        value={value.limit}
        onChange={(e) => onChange({ ...value, limit: e.target.value })}
      >
        {Object.entries(LIMITS).map(([id, label]) => (
          <option key={id} value={id}>
            {label}
          </option>
        ))}
      </Select>
      <Input
        type="number"
        step="any"
        aria-label={nameOf(column)}
        placeholder={`${min.toLocaleString()} to ${max.toLocaleString()} in this data`}
        value={value.amount}
        onChange={(e) => onChange({ ...value, amount: e.target.value })}
      />
    </div>
  );
}

function ListField({ column, value, onChange }) {
  return (
    <>
      <SearchableSelect
        label={column.label}
        value=""
        placeholder={value.length ? "Add another…" : "Choose…"}
        onChange={(v) => v && onChange([...value, v])}
        options={column.values.filter((v) => !value.includes(v))}
      />
      <div className="flex flex-wrap gap-2">
        {value.map((v) => (
          <button
            key={v}
            type="button"
            aria-label={`Remove ${v}`}
            onClick={() => onChange(value.filter((other) => other !== v))}
            className="mt-2 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-cyan-100 text-xs font-bold text-cyan-900 cursor-pointer"
          >
            {v} <X className="w-3 h-3" />
          </button>
        ))}
      </div>
    </>
  );
}

function ChoiceField({ column, value, onChange }) {
  return (
    <SearchableSelect
      label={column.label}
      value={value}
      onChange={onChange}
      options={column.values}
      placeholder="Choose…"
    />
  );
}

const FIELDS = { numeric: NumberField, list: ListField, categorical: ChoiceField };

/** Pick what matters and set a value for each. `value` holds only what was picked; see toContext. */
export default function ConstraintFields({ columns, value, onChange }) {
  const toggle = (column) => {
    const { [column.name]: picked, ...others } = value;
    onChange(picked === undefined ? { ...value, [column.name]: startOf(column) } : others);
  };

  return (
    <div className="space-y-4 font-third">
      <div className="flex flex-wrap gap-2">
        {columns.map((column) => {
          const on = column.name in value;
          return (
            <button
              key={column.name}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(column)}
              className={`px-3 py-1.5 rounded-full text-xs font-bold border cursor-pointer ${
                on
                  ? "bg-cyan-50 border-cyan-300 text-cyan-900"
                  : "bg-slate-50 border-slate-200 text-slate-600 hover:border-slate-300"
              }`}
            >
              {nameOf(column)}
            </button>
          );
        })}
      </div>

      {columns
        .filter((column) => column.name in value)
        .map((column) => {
          const Control = FIELDS[column.column_type];
          return (
            <div key={column.name}>
              <p className="text-xs font-bold text-slate-600 mb-1">{nameOf(column)}</p>
              <Control
                column={column}
                value={value[column.name]}
                onChange={(v) => onChange({ ...value, [column.name]: v })}
              />
            </div>
          );
        })}
    </div>
  );
}
