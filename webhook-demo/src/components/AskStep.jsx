"use client";

import { useId, useState } from "react";
import { Loader2, Send, Shuffle, X } from "lucide-react";
import { inWords, roundFor } from "@/lib/filters";
import AgentChat from "./AgentChat";
import { Button, Field, Panel, Problem, Select, Tabs } from "./ui";

const FIRST_FILTERS = 6;

/** A filter with more values than a list can show: type one, or pick a suggestion. */
function TypedValue({ filter, value, placeholder, onChange }) {
  const listId = useId();
  const [text, setText] = useState(value);
  const commit = (next) => next.trim() !== value && onChange(next.trim());
  return (
    <>
      <Field
        label={filter.label}
        list={listId}
        value={text}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(e) => {
          setText(e.target.value);
          // A picked suggestion counts at once; while typing, "Dan" may still become "Daniel".
          const { inputType } = e.nativeEvent;
          if (!inputType || inputType === "insertReplacementText") commit(e.target.value);
        }}
        onBlur={() => commit(text)}
        onKeyDown={(e) => {
          if (e.key !== "Enter" || text.trim() === value) return;
          e.preventDefault();
          commit(text);
        }}
      />
      <datalist id={listId}>
        {filter.values.map((v) => (
          <option key={v} value={v} />
        ))}
      </datalist>
    </>
  );
}

function FilterControl({ filter, value, onChange }) {
  const set = value !== undefined;
  const many = filter.total > filter.values?.length;
  if (filter.type === "list") {
    const chosen = value || [];
    const change = (next) => onChange(next.length ? next : undefined);
    return (
      <div className="min-w-0">
        {many ? (
          <TypedValue
            key={chosen.length} // empty again after each value
            filter={filter}
            value=""
            placeholder={set ? "Add another…" : "Any"}
            onChange={(v) => !chosen.includes(v) && change([...chosen, v])}
          />
        ) : (
          <Select label={filter.label} value="" onChange={(e) => change([...chosen, e.target.value])}>
            <option value="">{set ? "Add another…" : "Any"}</option>
            {filter.values
              .filter((v) => !chosen.includes(v))
              .map((v) => (
                <option key={v}>{v}</option>
              ))}
          </Select>
        )}
        {chosen.map((v) => (
          <button
            key={v}
            type="button"
            aria-label={`Remove ${v}`}
            onClick={() => change(chosen.filter((c) => c !== v))}
            className="inline-flex items-center gap-1 mt-2 mr-1.5 px-2.5 py-1 rounded-full bg-rose-100 text-xs font-bold text-rose-900 cursor-pointer"
          >
            {v} <X className="w-3 h-3" />
          </button>
        ))}
      </div>
    );
  }
  if (filter.type === "choice" && many) {
    return (
      <TypedValue
        key={value} // it can also change in the 3D view
        filter={filter}
        value={value ?? ""}
        placeholder="Any"
        onChange={(v) => onChange(v || undefined)}
      />
    );
  }
  if (filter.type === "choice") {
    return (
      <Select label={filter.label} value={value ?? ""} onChange={(e) => onChange(e.target.value || undefined)}>
        <option value="">Any</option>
        {filter.values.map((v) => (
          <option key={v}>{v}</option>
        ))}
      </Select>
    );
  }
  return (
    <div>
      <div className="flex items-center justify-between h-6 mb-1.5 text-sm">
        <span className="font-bold text-slate-800 truncate">{filter.label}</span>
        <span className="flex items-center gap-1 text-slate-600 whitespace-nowrap">
          {inWords(filter, value)}
          {set && (
            <button
              type="button"
              aria-label={`Clear ${filter.label}`}
              onClick={() => onChange(undefined)}
              className="p-1 rounded-lg hover:bg-slate-100 cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </span>
      </div>
      <input
        type="range"
        aria-label={filter.label}
        aria-valuetext={inWords(filter, value)}
        min={filter.min}
        max={filter.max}
        step={(filter.max - filter.min) / 100}
        value={value ?? (filter.min + filter.max) / 2}
        onChange={(e) => onChange(roundFor(filter, Number(e.target.value)))}
        className={`w-full h-10 cursor-pointer accent-rose-600 ${set ? "" : "opacity-40"}`}
      />
    </div>
  );
}

/** A request made of an item, a person or values. */
function RequestForm({ kind, choices, inputs, inputsError, query, onQuery, onShuffle, busy, error, onSend }) {
  const listId = useId();
  const [showAll, setShowAll] = useState(false);

  if (inputsError) return <Problem>{inputsError}</Problem>;
  if (!inputs) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
        <Loader2 className="w-4 h-4 animate-spin" /> Loading the model&apos;s options…
      </p>
    );
  }

  const byPerson = kind.id === "collaborative";
  const { filters } = inputs;
  const shown = showAll ? filters : filters.slice(0, FIRST_FILTERS);
  const setFilter = (name, value) => onQuery({ ...query, filters: { ...query.filters, [name]: value } });
  const wanted = Object.values(query.filters).filter((v) => v !== undefined).length;
  const ready = Boolean(query.choice.trim()) || wanted > 0;

  const submit = (e) => {
    e.preventDefault();
    if (ready) onSend();
  };

  return (
    <form onSubmit={submit} className="space-y-5">
      <div className="flex items-end gap-2">
        <div className="flex-1 min-w-0">
          <Field
            label={byPerson ? "Person" : filters.length ? "Similar to (optional)" : "Item they are looking at"}
            list={listId}
            value={query.choice}
            onChange={(e) => onQuery({ ...query, choice: e.target.value })}
            placeholder={choices[0]}
            autoComplete="off"
          />
        </div>
        <Button
          look="secondary"
          Icon={Shuffle}
          onClick={onShuffle}
          aria-label="Show others on the turntable"
          className="!py-[15px]"
        />
      </div>
      <datalist id={listId}>
        {choices.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>

      {filters.length > 0 && (
        <fieldset>
          <legend className="font-main text-lg font-bold text-slate-950 mb-3">What matters to you?</legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-5 gap-y-4">
            {shown.map((filter) => (
              <FilterControl
                key={filter.name}
                filter={filter}
                value={query.filters[filter.name]}
                onChange={(value) => setFilter(filter.name, value)}
              />
            ))}
          </div>
          {filters.length > FIRST_FILTERS && (
            <button
              type="button"
              aria-expanded={showAll}
              onClick={() => setShowAll(!showAll)}
              className="mt-3 text-sm font-bold text-cyan-800 underline underline-offset-4 cursor-pointer"
            >
              {showAll ? "Show fewer" : `Show ${filters.length - FIRST_FILTERS} more`}
            </button>
          )}
        </fieldset>
      )}

      <label className="block">
        <span className="block text-sm font-bold text-slate-800 mb-1.5">Results: {query.n}</span>
        <input
          type="range"
          min={3}
          max={12}
          value={query.n}
          onChange={(e) => onQuery({ ...query, n: Number(e.target.value) })}
          className="w-full accent-rose-600 cursor-pointer"
        />
      </label>

      {error && <Problem>{error}</Problem>}
      <Button type="submit" Icon={Send} loading={busy} disabled={!ready}>
        {ready
          ? "Get recommendations"
          : byPerson
            ? "Pick a person"
            : filters.length
              ? "Pick a value or an item"
              : "Pick an item"}
      </Button>
    </form>
  );
}

export default function AskStep({ kind, modelName, way, onWay, agent, onOpen, ...form }) {
  const { filters } = form.inputs || {};
  const ways = [
    { id: "pick", label: kind.pick === "Choose values" && filters?.length === 0 ? "Pick an item" : kind.pick },
    { id: "agent", label: "Talk with the agent" },
  ];
  return (
    <Panel title={kind.title} aside={<span className="text-sm text-slate-600">{modelName}</span>}>
      <div className="mb-5">
        <Tabs label="How to ask" tabs={ways} current={way} onChange={onWay} />
      </div>
      {way === "agent" ? <AgentChat agent={agent} onOpen={onOpen} /> : <RequestForm kind={kind} {...form} />}
    </Panel>
  );
}
