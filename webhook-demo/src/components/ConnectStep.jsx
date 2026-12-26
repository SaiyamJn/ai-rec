"use client";

import { useState } from "react";
import { ArrowRight, ArrowUpRight, KeyRound } from "lucide-react";
import { SHOP_COLORS } from "@/lib/kinds";
import MoveWebhooks from "./MoveWebhooks";
import { Button, Field, Panel, Problem } from "./ui";

const AIREC_APPS_URL = `${process.env.NEXT_PUBLIC_AIREC_DASHBOARD_URL || "http://localhost:5173"}/app/webhooks`;

const AirecLink = ({ children }) => (
  <a
    href={AIREC_APPS_URL}
    target="_blank"
    rel="noreferrer"
    className="inline-flex items-center gap-1.5 font-bold text-cyan-800 underline underline-offset-4"
  >
    {children} <ArrowUpRight className="w-4 h-4" />
  </a>
);

const Step = ({ number, title, children }) => (
  <li className="flex gap-4">
    <span className="grid place-items-center shrink-0 w-8 h-8 rounded-full bg-rose-600 text-white font-bold text-sm">
      {number}
    </span>
    <div className="flex-1 min-w-0 space-y-2">
      <h3 className="font-bold text-slate-950 leading-8">{title}</h3>
      {children}
    </div>
  </li>
);

function KeyForm({ problem, onConnect }) {
  const [apiKey, setApiKey] = useState("");
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState(problem);

  const submit = async (e) => {
    e.preventDefault();
    setChecking(true);
    setError(await onConnect(apiKey));
    setChecking(false);
  };

  return (
    <form onSubmit={submit} className="space-y-3">
      <Field
        label="API key"
        required
        value={apiKey}
        onChange={(e) => setApiKey(e.target.value)}
        autoComplete="off"
        spellCheck={false}
        hint="Your website's server keeps it. Visitors never see it. The website tells AiREC its webhook address by itself."
      />
      {error && <Problem>{error}</Problem>}
      <Button type="submit" Icon={KeyRound} loading={checking}>
        Connect
      </Button>
    </form>
  );
}

export default function ConnectStep({ connection, color, onColor, onConnect, onReceive, onDisconnect, onNext }) {
  const { webhookUrl, receives } = connection;
  if (!connection.connected) {
    return (
      <Panel title="Connect your website to AiREC">
        <ol className="space-y-6">
          <Step number={1} title="Register your website on AiREC">
            <AirecLink>Open AiREC&apos;s Webhooks page</AirecLink>
          </Step>
          <Step number={2} title="Paste the API key you get">
            <KeyForm problem={connection.error} onConnect={onConnect} />
          </Step>
        </ol>
      </Panel>
    );
  }
  return (
    <Panel title={`${connection.name} is connected`}>
      <dl className="space-y-4 text-sm mb-6">
        <div>
          <dt className="text-slate-600">API key, kept on this website&apos;s server</dt>
          <dd className="font-bold text-slate-900">••••{connection.keyEnd}</dd>
        </div>
        <div>
          <dt className="text-slate-600 mb-1">Webhooks go to</dt>
          <dd>
            {receives ? (
              <p className="font-bold text-slate-900 break-all">{webhookUrl}</p>
            ) : (
              <MoveWebhooks onReceive={onReceive}>
                {webhookUrl
                  ? `AiREC sends this app's webhooks to ${webhookUrl}, which is not this website.`
                  : "No webhook address yet. Recommendations work, but AiREC cannot send them here as well."}
              </MoveWebhooks>
            )}
          </dd>
        </div>
        <div>
          <dt className="text-slate-600 mb-2">Shop colour</dt>
          <dd className="flex gap-2">
            {Object.entries(SHOP_COLORS).map(([name, value]) => (
              <button
                key={name}
                type="button"
                aria-label={name}
                aria-pressed={color === value}
                onClick={() => onColor(value)}
                style={{ background: value }}
                className={`w-9 h-9 rounded-full cursor-pointer transition-transform hover:scale-110 ${
                  color === value ? "ring-3 ring-offset-2 ring-neutral-900" : ""
                }`}
              />
            ))}
          </dd>
        </div>
      </dl>
      <div className="flex flex-wrap gap-2">
        <Button Icon={ArrowRight} onClick={onNext}>
          Choose the data
        </Button>
        <Button look="secondary" onClick={onDisconnect}>
          Use another key
        </Button>
      </div>
    </Panel>
  );
}
