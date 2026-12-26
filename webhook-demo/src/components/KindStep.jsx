"use client";

import { ArrowRight, RefreshCw } from "lucide-react";
import { KINDS, readable } from "@/lib/kinds";
import UploadForm from "./UploadForm";
import { Button, Panel, Problem, Select, Tabs } from "./ui";

const TABS = [
  { id: "upload", label: "Upload my data" },
  { id: "models", label: "Use a trained model" },
];

function Models({ models, kindId, onKind, modelId, onModel, onNext }) {
  const ofKind = (id) => models.filter((m) => m.model_type === id);
  const choices = kindId ? ofKind(kindId) : [];
  return (
    <>
      <div role="group" aria-label="Kind of recommendation" className="space-y-2">
        {KINDS.map(({ id, title, text, data }) => {
          const available = ofKind(id).length > 0;
          const selected = id === kindId;
          return (
            <button
              key={id}
              type="button"
              aria-pressed={selected}
              disabled={!available}
              onClick={() => onKind(id)}
              className={`w-full text-left rounded-2xl border-2 px-4 py-3 transition-colors ${
                selected
                  ? "border-rose-500 bg-rose-50"
                  : available
                    ? "border-slate-200 hover:border-cyan-500 cursor-pointer"
                    : "border-slate-100 bg-slate-50 cursor-not-allowed"
              }`}
            >
              <span className={`block font-main text-lg font-bold ${available ? "text-slate-950" : "text-slate-600"}`}>
                {title}
              </span>
              <span className="block text-sm text-slate-600">
                {available ? text : `No trained model yet. It needs ${data}.`}
              </span>
            </button>
          );
        })}
      </div>
      {choices.length > 0 && (
        <div className="mt-5 space-y-5">
          <Select label="Model" value={modelId} onChange={(e) => onModel(Number(e.target.value))}>
            {choices.map((m) => (
              <option key={m.id} value={m.id}>
                {readable(m.name)} (#{m.id})
              </option>
            ))}
          </Select>
          <Button Icon={ArrowRight} onClick={onNext}>
            Continue
          </Button>
        </div>
      )}
    </>
  );
}

export default function KindStep({ tab, onTab, error, onReload, training, onUpload, ...models }) {
  return (
    <Panel title="What do you want to recommend?">
      <Tabs label="Data source" tabs={TABS} current={tab} onChange={onTab} />
      <div className="mt-5">
        {tab === "upload" ? (
          <UploadForm training={training} onUpload={onUpload} />
        ) : error ? (
          <div className="space-y-3">
            <Problem>{error}</Problem>
            <Button look="secondary" Icon={RefreshCw} onClick={onReload}>
              Try again
            </Button>
          </div>
        ) : (
          <Models {...models} />
        )}
      </div>
    </Panel>
  );
}
