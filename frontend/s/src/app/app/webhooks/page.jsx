"use client";

import { useEffect, useRef, useState } from "react";
import { Activity, Check, Copy, Globe, Key, Pencil, Plus, Send, Server, Trash2 } from "lucide-react";
import { toast } from "react-toastify";
import { API_WEBHOOK, webhooks } from "@/api";
import { Button, Card, EmptyState, ErrorNote, Field, Input, PageShell, StatCard } from "@/components/ui";
import useWorkspaceSummary from "@/hooks/useWorkspaceSummary";
import { AppsOrbit } from "@/scenes";

function ApiKey({ value }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error("Could not copy. Select the key and copy it manually.");
    }
  };
  return (
    <div className="flex items-center gap-2 p-3 bg-cyan-50 border border-cyan-200 rounded-xl">
      <Key className="w-4 h-4 text-rose-600 shrink-0" />
      <code className="flex-1 min-w-0 text-xs font-mono text-cyan-900 break-all">{value}</code>
      <button
        type="button"
        onClick={copy}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-800 text-white text-xs font-bold cursor-pointer"
      >
        {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
        {copied ? "Copied" : "Copy API key"}
      </button>
    </div>
  );
}

function RegisterApp({ onRegistered }) {
  const [appName, setAppName] = useState("");
  const [url, setUrl] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      setCreated(await webhooks("/apps/register", { method: "POST", json: { app_name: appName, webhook_url: url } }));
      setAppName("");
      setUrl("");
      onRegistered();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (created) {
    return (
      <Card className="p-6 lg:p-8 space-y-5 font-third">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 font-main">{created.app_name} is registered</h2>
          <p className="text-sm text-slate-600 mt-1">
            Copy this API key into your website. Its server sends the key as the{" "}
            <code className="text-xs">x-api-key</code> header to{" "}
            <code className="text-xs">POST {API_WEBHOOK}/api/recommend</code>.
          </p>
        </div>
        <ApiKey value={created.api_key} />
        <Button variant="secondary" Icon={Plus} onClick={() => setCreated(null)}>
          Register another
        </Button>
      </Card>
    );
  }
  return (
    <Card className="p-6 lg:p-8">
      <h2 className="text-2xl font-bold text-slate-900 font-main">Register an application</h2>
      <p className="text-sm text-slate-600 font-third mt-1 mb-6">
        You get an API key that lets your website ask for recommendations.
      </p>
      <form onSubmit={submit} className="space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <Field label="Application name">
            <Input
              required
              maxLength={100}
              value={appName}
              onChange={(e) => setAppName(e.target.value)}
              placeholder="My shop"
            />
          </Field>
          <Field label="Webhook URL (optional)" hint="Results and news about new models are also sent here.">
            <Input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://example.com/webhook"
            />
          </Field>
        </div>
        {error && <ErrorNote>{error}</ErrorNote>}
        <Button type="submit" loading={saving} Icon={Plus}>
          Register application
        </Button>
      </form>
    </Card>
  );
}

function WebhookUrl({ app, onChanged }) {
  const [draft, setDraft] = useState(null); // null: not editing
  const [busy, setBusy] = useState(false);
  const [test, setTest] = useState(null);

  const run = async (action) => {
    setBusy(true);
    setTest(null);
    try {
      await action();
    } catch (err) {
      setTest({ ok: false, error: err.message });
    } finally {
      setBusy(false);
    }
  };
  const save = (e) => {
    e.preventDefault();
    run(async () => {
      await webhooks(`/apps/${app.id}`, { method: "PATCH", json: { webhook_url: draft } });
      setDraft(null);
      onChanged();
    });
  };
  const sendTest = () => run(async () => setTest(await webhooks(`/apps/${app.id}/test`, { method: "POST" })));

  return (
    <div className="space-y-3">
      {draft === null ? (
        <>
          <p className="flex items-center gap-2 text-sm text-slate-600">
            <Globe className="w-4 h-4 text-cyan-600 shrink-0" />
            <span className="break-all">{app.webhook_url || "No webhook URL"}</span>
          </p>
          <div className="flex flex-wrap gap-2">
            {app.webhook_url && (
              <Button variant="secondary" Icon={Send} loading={busy} onClick={sendTest} className="!px-4 !py-2">
                Send test
              </Button>
            )}
            <Button
              variant="secondary"
              Icon={Pencil}
              onClick={() => setDraft(app.webhook_url || "")}
              className="!px-4 !py-2"
            >
              {app.webhook_url ? "Change URL" : "Add webhook URL"}
            </Button>
          </div>
        </>
      ) : (
        <form onSubmit={save} className="space-y-2">
          <Input
            type="url"
            autoFocus
            aria-label={`Webhook URL of ${app.app_name}`}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="https://example.com/webhook"
          />
          <div className="flex gap-2">
            <Button type="submit" loading={busy} className="!px-4 !py-2">
              Save
            </Button>
            <Button variant="secondary" onClick={() => setDraft(null)} className="!px-4 !py-2">
              Cancel
            </Button>
          </div>
        </form>
      )}
      {test && (
        <p role="status" className={`text-sm font-bold ${test.ok ? "text-cyan-800" : "text-rose-700"}`}>
          {test.ok ? "Your website received the test webhook." : `The webhook did not get through. ${test.error}`}
        </p>
      )}
    </div>
  );
}

export default function Webhooks() {
  const { apps, totalRequests, loading, error, reload } = useWorkspaceSummary();
  const [selectedId, setSelectedId] = useState(null);
  const selectedRef = useRef(null);

  useEffect(() => {
    selectedRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [selectedId]);

  const remove = async (app) => {
    if (!window.confirm(`Delete ${app.app_name}? Its API key stops working at once.`)) return;
    try {
      await webhooks(`/apps/${app.id}`, { method: "DELETE" });
      reload();
    } catch (err) {
      toast.error(err.message);
    }
  };

  return (
    <PageShell
      title="Webhooks and API keys"
      description="Register your website to use the recommendation engine there."
    >
      {error && <ErrorNote>{error}</ErrorNote>}

      <RegisterApp onRegistered={reload} />

      {apps.length > 0 && (
        <AppsOrbit apps={apps} selectedId={selectedId} onSelect={setSelectedId} className="h-[320px] sm:h-[440px]" />
      )}

      <div className="grid grid-cols-2 gap-4">
        <StatCard label="Registered apps" value={loading ? "—" : apps.length} Icon={Server} />
        <StatCard
          label="API requests"
          value={loading ? "—" : totalRequests.toLocaleString()}
          hint="All time"
          Icon={Activity}
        />
      </div>

      <Card className="p-6 lg:p-8">
        <h2 className="text-2xl font-bold text-slate-900 font-main mb-6">Registered applications</h2>
        {loading ? (
          <p className="text-sm text-slate-500 font-third py-8 text-center">Loading applications…</p>
        ) : apps.length === 0 ? (
          <EmptyState Icon={Globe} title="No applications yet">
            Register your first one above.
          </EmptyState>
        ) : (
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {apps.map((app) => (
              <li
                key={app.id}
                ref={app.id === selectedId ? selectedRef : null}
                className={`min-w-0 p-5 border rounded-2xl space-y-4 font-third transition-colors ${
                  app.id === selectedId ? "border-rose-500 bg-rose-50" : "border-slate-200"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="text-lg font-bold text-slate-900 font-main break-words">{app.app_name}</h3>
                    <p className="text-xs text-slate-500">
                      {app.request_count.toLocaleString()} requests, registered{" "}
                      {new Date(app.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => remove(app)}
                    aria-label={`Delete ${app.app_name}`}
                    className="p-2 rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700 cursor-pointer"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
                <ApiKey value={app.api_key} />
                <WebhookUrl app={app} onChanged={reload} />
              </li>
            ))}
          </ul>
        )}
      </Card>
    </PageShell>
  );
}
