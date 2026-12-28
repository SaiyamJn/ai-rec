"use client";

import { useState } from "react";
import { ChevronDown, KeyRound, Loader2, RotateCcw } from "lucide-react";
import { Button, Empty, PageTitle, Panel } from "@/components/ui";
import { calls, catalogue, connection, disconnect, trainAgain } from "@/lib/airec";
import { startOver } from "@/lib/desk";
import { SHOW } from "@/lib/show";
import { useValue } from "@/lib/store";

const STATUS = {
  ready: { text: "Ready", look: "text-emerald-700" },
  training: { text: "Learning", look: "text-cyan-800" },
  failed: { text: "Failed", look: "text-rose-700" },
};
const KINDS = {
  recommend: { text: "Recommend", look: "bg-rose-100 text-rose-800" },
  "events/click": { text: "Click", look: "bg-cyan-100 text-cyan-900" },
  "events/skip": { text: "Skip", look: "bg-slate-200 text-slate-800" },
  "events/rating": { text: "Rating", look: "bg-amber-100 text-amber-900" },
};
const time = new Intl.DateTimeFormat("en-GB", { timeStyle: "medium" });

function Call({ at, path, domain, title, json, ok, ms, found }) {
  const [opened, setOpened] = useState(false);
  const rows = useValue(catalogue)?.[domain];
  const { text, look } = KINDS[path];
  return (
    <li className="rounded-2xl border border-slate-200 bg-white">
      <button
        type="button"
        aria-expanded={opened}
        onClick={() => setOpened(!opened)}
        className="w-full flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-left text-sm cursor-pointer"
      >
        <span className="w-16 text-slate-500 tabular-nums">{time.format(at)}</span>
        <span className={`w-24 text-center rounded-full px-2.5 py-1 text-xs font-bold ${look}`}>{text}</span>
        <span className="flex-1 min-w-48 font-bold text-slate-950">{title}</span>
        <span className={ok ? "text-slate-600" : "font-bold text-rose-700"}>
          {ok ? `${found ? `${found.length} found, ` : ""}${ms} ms` : "Failed"}
        </span>
        <ChevronDown className={`w-4 h-4 text-slate-500 transition-transform ${opened ? "rotate-180" : ""}`} />
      </button>
      {opened && (
        <div className={`px-4 pb-4 grid gap-3 ${found ? "lg:grid-cols-2" : ""}`}>
          <pre className="rounded-2xl bg-neutral-900 p-4 text-xs leading-relaxed text-cyan-100 overflow-x-auto">
            POST /api/{path}
            {"\n"}
            {JSON.stringify(json, null, 2)}
          </pre>
          {found && (
            <ol className="rounded-2xl bg-slate-50 p-4 text-sm text-slate-700 space-y-1 list-decimal list-inside">
              {found.map((item) => (
                <li key={item.item_id}>
                  {rows?.has(item.title) ? SHOW[domain].name(rows.get(item.title)) : item.title}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </li>
  );
}

export default function Activity() {
  const { name, keyEnd, models } = useValue(connection);
  const all = useValue(calls);
  const failed = Object.values(models).some((model) => model.status === "failed");
  return (
    <>
      <PageTitle title="Behind the scenes">
        Every recommendation on this platform is a request to AiREC, made by itself from what you do here. This is what
        went back and forth since the page was opened.
      </PageTitle>
      <div className="max-lg:order-3 grid gap-5 lg:grid-cols-2">
        <Panel title="Connection">
          <div className="space-y-4">
            <p className="text-sm leading-relaxed text-slate-600">
              Connected as <b className="text-slate-900">{name}</b> with the API key ending in{" "}
              <b className="text-slate-900">{keyEnd}</b>.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button look="secondary" small Icon={KeyRound} onClick={disconnect}>
                Use another key
              </Button>
              <Button look="secondary" small Icon={RotateCcw} onClick={startOver}>
                Forget what I did
              </Button>
            </div>
          </div>
        </Panel>
        <Panel title="What AiREC knows">
          <ul className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-3 text-sm">
            {Object.entries(models).map(([domain, { id, status, error }]) => (
              <li key={domain} className="min-w-0">
                <span className="block font-bold text-slate-950">{SHOW[domain].title}</span>
                <span className={`flex items-center gap-1 text-xs font-bold ${STATUS[status].look}`} title={error}>
                  {status === "training" && <Loader2 className="w-3 h-3 animate-spin" />}
                  {STATUS[status].text}
                  {id && <span className="font-normal text-slate-500">model {id}</span>}
                </span>
              </li>
            ))}
          </ul>
          {failed && (
            <Button small onClick={trainAgain} className="mt-4">
              Try again
            </Button>
          )}
        </Panel>
      </div>
      <section aria-label="Requests" className="max-lg:order-5">
        {all.length > 0 ? (
          <ul className="space-y-2">
            {all.map((call) => (
              <Call key={call.id} {...call} />
            ))}
          </ul>
        ) : (
          <Empty>
            <p>Nothing yet. Open another page, and come back.</p>
          </Empty>
        )}
      </section>
    </>
  );
}
