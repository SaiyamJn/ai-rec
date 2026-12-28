"use client";

import { useState } from "react";
import { ArrowUpRight, KeyRound, Loader2 } from "lucide-react";
import { connectWith, disconnect } from "@/lib/airec";
import Stage from "@/scene/Stage";
import Brand from "./Brand";
import { Button, Field, Panel, Problem, TextButton } from "./ui";

const AIREC_APPS_URL = `${process.env.NEXT_PUBLIC_AIREC_DASHBOARD_URL || "http://localhost:5173"}/app/webhooks`;

function KeyForm({ problem }) {
  const [apiKey, setApiKey] = useState("");
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState(problem);

  const submit = async (e) => {
    e.preventDefault();
    setChecking(true);
    const wrong = await connectWith(apiKey);
    if (!wrong) return; // the platform opens
    setError(wrong);
    setChecking(false);
  };

  return (
    <Panel title="Connect AiREC">
      <form onSubmit={submit} className="space-y-4">
        <Field
          label="API key"
          required
          autoFocus
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          autoComplete="off"
          spellCheck={false}
          hint="This is all it needs. The key stays on this website's server, and visitors never see it."
        />
        {error && <Problem>{error}</Problem>}
        <Button type="submit" Icon={KeyRound} loading={checking} className="w-full">
          Connect
        </Button>
        <a
          href={AIREC_APPS_URL}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 text-sm font-bold text-cyan-800 underline underline-offset-4"
        >
          Get a key on AiREC <ArrowUpRight className="w-4 h-4" />
        </a>
      </form>
    </Panel>
  );
}

/** The only thing to set up: the API key. */
export default function Connect({ link }) {
  return (
    <main className="max-w-6xl mx-auto px-5 lg:px-10 py-8 min-h-screen grid lg:grid-cols-[minmax(0,1fr)_420px] gap-8 items-center">
      <div className="space-y-6">
        <Brand />
        <h1 className="font-main text-4xl lg:text-6xl font-bold tracking-tight text-balance text-neutral-900">
          Ship, store and restock with a little help
        </h1>
        <p className="max-w-xl leading-relaxed text-slate-600">
          A logistics platform that recommends carriers, lanes, warehouses and suppliers while you work. Nobody fills in
          a form for it: your AiREC goes by what people do here.
        </p>
        <Stage path="" className="h-[300px] lg:h-[380px]" />
      </div>
      {link.keyEnd ? (
        <Panel title="Waiting for AiREC">
          <div className="space-y-4">
            <Problem>{link.error}</Problem>
            <p className="flex items-center gap-2 text-sm text-slate-600">
              <Loader2 className="w-4 h-4 shrink-0 animate-spin text-cyan-700" /> The key ending in {link.keyEnd} is
              saved. This page goes on by itself as soon as AiREC answers.
            </p>
            <TextButton onClick={disconnect}>Use another key</TextButton>
          </div>
        </Panel>
      ) : (
        <KeyForm problem={link.error} />
      )}
    </main>
  );
}
