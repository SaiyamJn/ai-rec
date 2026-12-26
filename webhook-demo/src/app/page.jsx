"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { useReducedMotion } from "framer-motion";
import { Layers } from "lucide-react";
import AskStep from "@/components/AskStep";
import ConnectStep from "@/components/ConnectStep";
import Inbox from "@/components/Inbox";
import KindStep from "@/components/KindStep";
import ResultsStep from "@/components/ResultsStep";
import Steps from "@/components/Steps";
import { airec, errorText } from "@/lib/airec";
import { eventOf, itemName, matchingCall } from "@/lib/delivery";
import { toRequest } from "@/lib/filters";
import { newId } from "@/lib/id";
import { kindOf, readable, SHOP_COLORS } from "@/lib/kinds";
import useAgent from "@/lib/useAgent";
import useConnection from "@/lib/useConnection";
import useInbox from "@/lib/useInbox";
import { useChoices, useInputs, useModels } from "@/lib/useModels";
import useTraining from "@/lib/useTraining";

const Stage = dynamic(() => import("@/scene/Stage"), { ssr: false });

const WEBHOOK_WAIT_MS = 6000;
const FLIGHT_MS = 1200;
const MAX_CALLS = 50;
const ON_TURNTABLE = 10;
const COLORS = Object.values(SHOP_COLORS);
const EMPTY_QUERY = { choice: "", filters: {}, n: 8 };
const NO_INPUTS = { items: [], users: [], filters: [] };

const STATIONS = { app: "plaza", kind: "gallery", ask: "picker", results: "shelf", webhooks: "plaza" };
const HINTS = {
  app: "Click the shop to change its colour. Drag to look around.",
  kind: "Click a stand to choose it.",
  item: "Click an item on the turntable. Drag to spin it.",
  person: "Click a person on the turntable. Drag to spin it.",
  needs: "Click a tube to set it, or an item to find similar ones. Drag to spin.",
  agent: "Click the agent for an idea of what to ask, or anything around it to ask about that one.",
  answered: "The closer to the agent, the better the match. Click a product to find it in the answer.",
  results: "Click a product to pick it up.",
  webhooks: "Click a parcel to open it.",
  busy: "Your request is on its way to AiREC.",
  training: "AiREC is learning from your data.",
};

let nextFlight = 0;
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export default function CustomerApp() {
  const reduced = useReducedMotion();
  const { connection, connect, disconnect, receive } = useConnection();
  const { mode, deliveries, connected } = useInbox();
  const [step, setStep] = useState("app");
  const [color, setColor] = useState(COLORS[0]);
  const [tab, setTab] = useState(null);
  const [kindId, setKindId] = useState(null);
  const [pickedModelId, setPickedModelId] = useState(null);
  const [way, setWay] = useState("pick"); // to ask: "pick" values, or talk with the "agent"
  const [query, setQuery] = useState(EMPTY_QUERY);
  const [offset, setOffset] = useState(0);
  const [calls, setCalls] = useState([]); // newest first
  const [askError, setAskError] = useState("");
  const [busy, setBusy] = useState(false);
  const [flights, setFlights] = useState([]);
  const [active, setActive] = useState(null);
  const [feedback, setFeedback] = useState({}); // by position in the latest results
  const [parcelId, setParcelId] = useState(null);
  const [waitedFor, setWaitedFor] = useState(null); // start time of a call whose webhook is overdue
  const [movedAfter, setMovedAfter] = useState(null); // start time of the last call before the webhooks came here

  const isConnected = Boolean(connection?.connected);
  const trained = deliveries.filter((d) => eventOf(d) === "model_ready").length;
  const { models, error: modelsError, add, reload } = useModels(isConnected, trained);
  const model = models.find((m) => m.id === pickedModelId) || models.find((m) => m.model_type === kindId);
  const { inputs, error: inputsError } = useInputs(isConnected, model?.id);
  const availableKinds = useMemo(() => new Set(models.map((m) => m.model_type)), [models]);

  const shop = { name: connection?.name || "Your website", color };
  const people = kindId === "collaborative";
  const latest = calls[0];
  const webhook = latest && deliveries.find((d) => matchingCall(d, [latest]));
  const results = latest?.body.recommendations || [];

  const firstChoices = (people ? inputs?.users : inputs?.items) || NO_INPUTS.items;
  const allChoices = useChoices(model?.id, firstChoices, query.choice.trim());
  const turntable = useMemo(() => {
    const start = offset < allChoices.length ? offset : 0; // a search can leave fewer
    const shown = allChoices.slice(start, start + ON_TURNTABLE);
    if (!query.choice || shown.includes(query.choice)) return shown;
    return allChoices.includes(query.choice) ? [query.choice, ...shown.slice(1)] : shown;
  }, [allChoices, offset, query.choice]);

  useEffect(() => {
    if (!latest || webhook) return;
    const timer = setTimeout(() => setWaitedFor(latest.startedAt), WEBHOOK_WAIT_MS);
    return () => clearTimeout(timer);
  }, [latest, webhook]);

  const fly = (kind) => setFlights((prev) => [...prev, { id: nextFlight++, kind }]);
  const land = useCallback((id) => setFlights((prev) => prev.filter((f) => f.id !== id)), []);

  /** Makes a call the one on the Results step. */
  const showCall = (call) => {
    setCalls((prev) => [call, ...prev.filter((c) => c !== call)].slice(0, MAX_CALLS));
    setFeedback({});
    setActive(null);
  };

  const startModel = (kind, id) => {
    setTab("models");
    setKindId(kind);
    setPickedModelId(id);
    setQuery(EMPTY_QUERY);
    setOffset(0);
    setAskError("");
  };
  const { training, start } = useTraining((ready) => {
    add(ready);
    fly("response");
    startModel(ready[0].model_type, ready[0].id);
    setStep((now) => (now === "kind" ? "ask" : now));
  });
  const upload = (name, uploads) => {
    fly("request");
    start(name, uploads);
  };
  const setFilter = (name, value) => setQuery((q) => ({ ...q, filters: { ...q.filters, [name]: value } }));

  const send = async () => {
    const choice = query.choice.trim();
    const wanted = inputs.filters.filter((f) => query.filters[f.name] !== undefined);
    const filters = Object.fromEntries(wanted.map((f) => [f.name, toRequest(f, query.filters[f.name])]));
    const json = {
      project_id: model.id,
      ...(choice && { [people ? "user_id" : "item_title"]: choice }),
      ...(Object.keys(filters).length > 0 && { filters }),
      n: query.n,
      correlation_id: newId(), // comes back in the webhook
    };
    const flight = reduced ? 0 : FLIGHT_MS;
    setAskError("");
    setBusy(true);
    fly("request");
    const [reply] = await Promise.all([airec("recommend", json), wait(flight)]);
    fly(reply.ok ? "response" : "failed");
    await wait(flight);
    setBusy(false);
    if (!reply.ok) return setAskError(errorText(reply));
    showCall({ ...reply, path: "recommend", json });
    setStep("results");
  };

  const sendFeedback = async (index, type, fields) => {
    const item = results[index];
    const { project_id, user_id } = latest.json;
    const reply = await airec(`events/${type}`, {
      project_id,
      user_id,
      item_id: item.item_id,
      item_title: itemName(item),
      ...fields,
    });
    fly("event");
    setFeedback((prev) => {
      const before = prev[index] || { count: 0 };
      if (!reply.ok) return { ...prev, [index]: { ...before, error: errorText(reply) } };
      const change = {
        click: { clicked: true, skipped: false },
        skip: { skipped: true },
        rating: { rating: fields?.rating_value },
      };
      return { ...prev, [index]: { ...before, ...change[type], error: "", count: before.count + 1 } };
    });
  };

  const setMode = (next) =>
    fetch("/api/inbox", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: next }),
    });
  const clear = () => {
    setParcelId(null);
    fetch("/api/inbox", { method: "DELETE" });
  };
  const openParcel = (id) => {
    setParcelId(id);
    if (id) setStep("webhooks");
  };

  const open = {
    app: !busy,
    kind: isConnected && !busy,
    ask: Boolean(isConnected && model) && !busy,
    results: Boolean(latest) && !busy,
    webhooks: !busy,
  };
  const current = open[step] || busy ? step : "app";
  const talking = current === "ask" && way === "agent";
  const agent = useAgent(model?.id, talking, showCall);
  const { examples = [] } = agent.guide || {};

  const receiveHere = async () => {
    const problem = await receive();
    if (!problem) setMovedAfter(latest?.startedAt);
    return problem;
  };
  const leave = () => {
    disconnect();
    setKindId(null);
    setCalls([]);
    setQuery(EMPTY_QUERY);
    agent.forgetAll();
  };

  // Every step starts at the top of the page, where its scene is.
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
  }, [current, busy, reduced]);

  const askHint = people ? "person" : inputs?.filters.length ? "needs" : "item";
  const learning = current === "kind" && Boolean(training) && training.status !== "failed";
  const agentHint = agent.latest ? "answered" : "agent";
  const hint = busy ? "busy" : learning ? "training" : talking ? agentHint : current === "ask" ? askHint : current;

  const panels = {
    app: () =>
      connection && (
        <ConnectStep
          connection={connection}
          color={color}
          onColor={setColor}
          onConnect={connect}
          onReceive={receiveHere}
          onDisconnect={leave}
          onNext={() => setStep("kind")}
        />
      ),
    kind: () => (
      <KindStep
        tab={tab || (models.length ? "models" : "upload")}
        onTab={setTab}
        training={training}
        onUpload={upload}
        models={models}
        error={modelsError}
        kindId={kindId}
        onKind={(id) => startModel(id, null)}
        modelId={model?.id}
        onModel={(id) => startModel(kindId, id)}
        onReload={reload}
        onNext={() => setStep("ask")}
      />
    ),
    ask: () => (
      <AskStep
        key={model.id}
        kind={kindOf(kindId)}
        modelName={readable(model.name)}
        way={way}
        onWay={setWay}
        agent={agent}
        onOpen={(call) => {
          if (call !== latest) showCall(call);
          setStep("results");
        }}
        choices={allChoices}
        inputs={inputs}
        inputsError={inputsError}
        query={query}
        onQuery={setQuery}
        onShuffle={() => setOffset((o) => (o + ON_TURNTABLE < allChoices.length ? o + ON_TURNTABLE : 0))}
        busy={busy}
        error={askError}
        onSend={send}
      />
    ),
    results: () => (
      <ResultsStep
        call={latest}
        active={active}
        onActive={setActive}
        feedback={feedback}
        onFeedback={sendFeedback}
        webhook={{
          delivery: webhook,
          moved: movedAfter === latest.startedAt,
          late: waitedFor === latest.startedAt || !connection.receives,
          online: connected,
          connection,
          onOpen: () => openParcel(webhook.id),
          onReceive: receiveHere,
        }}
        onAskAgain={() => setStep("ask")}
        onOtherKind={() => setStep("kind")}
      />
    ),
    webhooks: () => (
      <Inbox
        mode={mode}
        deliveries={deliveries}
        calls={calls}
        selectedId={parcelId}
        onSelect={openParcel}
        onMode={setMode}
        onClear={clear}
      />
    ),
  };

  return (
    <div className="max-w-6xl mx-auto px-5 sm:px-8 py-6 lg:py-10 lg:grid lg:grid-cols-[minmax(0,1fr)_440px] lg:gap-8 lg:items-start">
      <div className="relative lg:sticky lg:top-10 lg:h-[min(calc(100vh-5rem),620px)] lg:flex lg:flex-col lg:justify-between">
        <header className="relative z-10 pointer-events-none">
          <p className="flex items-center gap-3 mb-4 font-main text-xl font-bold text-neutral-900">
            <span className="grid place-items-center w-10 h-10 rounded-2xl bg-gradient-to-br from-rose-700 via-neutral-950 to-cyan-700">
              <Layers className="w-5 h-5 text-white" />
            </span>
            AiREC customer demo
          </p>
          <h1 className="font-main text-3xl sm:text-4xl font-bold tracking-tight text-balance text-neutral-900">
            Add recommendations to your app
          </h1>
        </header>
        <Stage
          station={busy || learning ? "plaza" : talking ? "agent" : STATIONS[current]}
          label="A 3D view of the current step. Everything in it can also be done in the panel."
          className="h-[300px] sm:h-[400px] lg:!absolute lg:inset-0 lg:h-full"
          plaza={{
            shop,
            open: isConnected,
            mode,
            busy: busy || learning,
            flights,
            onLanded: land,
            deliveries,
            selectedId: parcelId,
            onSelect: openParcel,
            onShop: () => setColor((c) => COLORS[(COLORS.indexOf(c) + 1) % COLORS.length]),
          }}
          gallery={{ availableKinds, kindId, onKind: (id) => startModel(id, null) }}
          picker={{
            choices: turntable,
            people,
            chosen: query.choice,
            onChoose: (choice) => setQuery((q) => ({ ...q, choice })),
            filters: inputs?.filters || NO_INPUTS.filters,
            values: query.filters,
            onFilter: setFilter,
          }}
          agent={{
            thinking: agent.thinking,
            results: agent.latest?.body.recommendations || [],
            active: agent.active,
            onActive: agent.setActive,
            choices: turntable,
            people,
            onChoice: (name) => agent.setMessage(people ? `Something for ${name}` : `Something like ${name}`),
            onIdea: () => agent.setMessage(examples[(examples.indexOf(agent.message) + 1) % examples.length] || ""),
          }}
          shelf={{ items: results, active, onActive: setActive, feedback }}
        />
        <p className="relative z-10 pointer-events-none font-sec text-sm text-slate-600 pb-5 lg:pb-0 text-center lg:text-left">
          {HINTS[hint]}
        </p>
      </div>

      <main className="space-y-4 min-w-0">
        <Steps
          step={current}
          open={open}
          counts={{ results: results.length, webhooks: deliveries.length }}
          onStep={setStep}
        />
        {panels[current]()}
      </main>
    </div>
  );
}
