"use client";

import { useState, useSyncExternalStore } from "react";
import { ArrowRight, ArrowUpRight, Check, Copy, KeyRound } from "lucide-react";
import { SHOP_COLORS } from "@/lib/kinds";
import { Button, Field, Panel, Problem } from "./ui";

const AIREC_APPS_URL = `${process.env.NEXT_PUBLIC_AIREC_DASHBOARD_URL || "http://localhost:5173"}/app/webhooks`;

const useWebhookAddress = () =>
  useSyncExternalStore(
    () => () => {},
    () => `${window.location.origin}/api/webhook`,
    () => "",
  );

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

function WebhookAddress() {
  const address = useWebhookAddress();
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex items-center gap-2 rounded-2xl bg-slate-100 pl-4 pr-2 py-2">
      <code className="flex-1 min-w-0 text-sm text-slate-900 break-all">{address}</code>
      <Button
        look="secondary"
        Icon={copied ? Check : Copy}
        aria-label="Copy the webhook address"
        onClick={() => navigator.clipboard.writeText(address).then(() => setCopied(true))}
        className="!px-3 !py-2"
      />
    </div>
  );
}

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
        hint="Your website's server keeps it. Visitors never see it."
      />
      {error && <Problem>{error}</Problem>}
      <Button type="submit" Icon={KeyRound} loading={checking}>
        Connect
      </Button>
    </form>
  );
}

/** Says when AiREC does not send webhooks to this website. The host may differ: this computer has several names. */
function WebhookStatus({ url }) {
  const address = useWebhookAddress();
  const place = (link) => (URL.canParse(link) ? new URL(link).port + new URL(link).pathname : "");
  if (url && place(url) === place(address)) {
    return <p className="font-bold text-slate-900 break-all">{url}</p>;
  }
  return (
    <div className="space-y-3">
      <Problem>
        {url
          ? `AiREC sends this app's webhooks to ${url}, which is not this website.`
          : "No webhook address yet. Recommendations work, but AiREC cannot tell this website when a model is ready."}
      </Problem>
      <p className="text-slate-700">
        <AirecLink>Edit the app on AiREC</AirecLink> and give it this address:
      </p>
      <WebhookAddress />
    </div>
  );
}

export default function ConnectStep({ connection, color, onColor, onConnect, onDisconnect, onNext }) {
  if (!connection.connected) {
    return (
      <Panel title="Connect your website to AiREC">
        <ol className="space-y-6">
          <Step number={1} title="Register your website on AiREC">
            <AirecLink>Open AiREC&apos;s Webhooks page</AirecLink>
          </Step>
          <Step number={2} title="Use this webhook address there">
            <WebhookAddress />
          </Step>
          <Step number={3} title="Paste the API key you get">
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
            <WebhookStatus url={connection.webhookUrl} />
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
          Choose a recommendation
        </Button>
        <Button look="secondary" onClick={onDisconnect}>
          Use another key
        </Button>
      </div>
    </Panel>
  );
}
