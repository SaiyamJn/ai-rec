"use client";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Copy, Eye, Loader2, MousePointerClick, SkipForward, Star } from "lucide-react";
import MoveWebhooks from "./MoveWebhooks";
import Result from "./Result";
import { Button, Panel, Problem } from "./ui";

const ACTIONS = [
  { type: "click", label: "Open it", Icon: MousePointerClick },
  { type: "dwell", label: "Look for 5 s", Icon: Eye, fields: { dwell_time_ms: 5000 } },
  { type: "skip", label: "Skip it", Icon: SkipForward },
];

function Feedback({ feedback, onFeedback }) {
  return (
    <div className="px-4 pb-4 space-y-3">
      <div className="flex flex-wrap gap-2">
        {ACTIONS.map(({ type, label, Icon, fields }) => (
          <Button
            key={type}
            look="secondary"
            Icon={Icon}
            onClick={() => onFeedback(type, fields)}
            className="!px-3 !py-2"
          >
            {label}
          </Button>
        ))}
      </div>
      <div role="group" aria-label="Rate it" className="flex">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            aria-label={`${n} of 5 stars`}
            onClick={() => onFeedback("rating", { rating_value: n })}
            className="p-1 cursor-pointer transition-transform hover:scale-125"
          >
            <Star
              className={`w-6 h-6 text-amber-500 ${n <= (feedback?.rating || 0) ? "fill-amber-500" : "fill-transparent"}`}
            />
          </button>
        ))}
      </div>
      {feedback?.error ? (
        <Problem>{feedback.error}</Problem>
      ) : (
        <p role="status" className="text-sm text-slate-600">
          {feedback?.count
            ? `AiREC accepted ${feedback.count} event${feedback.count > 1 ? "s" : ""}.`
            : "What does your shopper do?"}
        </p>
      )}
    </div>
  );
}

function Code({ call }) {
  const [copied, setCopied] = useState(false);
  const code = `const res = await fetch("http://localhost:3001/api/${call.path}", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "x-api-key": process.env.AIREC_API_KEY,
  },
  body: JSON.stringify(${JSON.stringify(call.json, null, 2).replaceAll("\n", "\n  ")}),
});
const { ${call.path === "agent" ? "answer_text, " : ""}recommendations } = await res.json();`;
  return (
    <details className="group mt-6">
      <summary className="flex items-center gap-2 font-bold text-sm text-cyan-800 cursor-pointer list-none">
        <ChevronDown className="w-4 h-4 transition-transform group-open:rotate-180" /> Use this in your own code
      </summary>
      <pre className="mt-3 max-h-72 overflow-auto rounded-2xl bg-neutral-950 text-cyan-100 text-xs leading-relaxed p-4">
        {code}
      </pre>
      <Button
        look="secondary"
        Icon={copied ? Check : Copy}
        onClick={() => navigator.clipboard.writeText(code).then(() => setCopied(true))}
        className="mt-3 !py-2"
      >
        {copied ? "Copied" : "Copy"}
      </Button>
    </details>
  );
}

/** Whether the webhook with the same results came, or else why not. `moved`: the app's webhooks went elsewhere until now. */
function WebhookNote({ call, delivery, moved, late, online, connection, onOpen, onReceive }) {
  if (delivery) {
    return (
      <button
        type="button"
        onClick={onOpen}
        className="w-full rounded-2xl bg-cyan-50 px-4 py-3 text-left text-sm text-cyan-950 cursor-pointer hover:bg-cyan-100"
      >
        <b>Webhook received.</b> It matches the API answer and came {Math.max(delivery.receivedAt - call.startedAt, 0)}{" "}
        ms after the request. <span className="underline underline-offset-4">Open the parcel</span>
      </button>
    );
  }
  if (moved) {
    return (
      <p role="status" className="rounded-2xl bg-cyan-50 px-4 py-3 text-sm text-cyan-950">
        <b>Done.</b> AiREC sends this app&apos;s webhooks here from now on. Your next request brings one.
      </p>
    );
  }
  if (!late) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
        <Loader2 className="w-4 h-4 animate-spin" /> Waiting for the webhook…
      </p>
    );
  }
  if (!online) {
    return <Problem>This page lost the connection to its own server, so it cannot show new webhooks.</Problem>;
  }
  const { webhookUrl, receives } = connection;
  if (receives) {
    return (
      <Problem>
        The API answered, but the webhook did not arrive. AiREC sends it to {webhookUrl}. “Send test” on AiREC&apos;s
        Webhooks page shows what goes wrong.
      </Problem>
    );
  }
  return (
    <MoveWebhooks onReceive={onReceive}>
      {webhookUrl
        ? `The API answered. The webhook went to ${webhookUrl}, which is not this website.`
        : "The API answered. No webhook came, because AiREC has no webhook address for this app yet."}
    </MoveWebhooks>
  );
}

export default function ResultsStep({
  call,
  active,
  onActive,
  feedback,
  onFeedback,
  webhook,
  onAskAgain,
  onOtherKind,
}) {
  const items = call.body.recommendations;
  const activeRef = useRef(null);
  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [active]);

  return (
    <Panel title={items.length ? `${items.length} recommendations` : "No recommendations"}>
      {call.body.answer_text && <p className="mb-4 text-sm text-slate-800 break-words">{call.body.answer_text}</p>}
      {items.length === 0 ? (
        <p className="text-sm text-slate-600 mb-5">The model found nothing for this request. Try another choice.</p>
      ) : (
        <>
          <WebhookNote call={call} {...webhook} />
          <ol aria-label="Recommendations" className="mt-4 mb-6 divide-y divide-slate-200 border-y border-slate-200">
            {items.map((item, i) => {
              const open = i === active;
              const { rating, clicked, skipped } = feedback[i] || {};
              const state = [clicked && "opened", skipped && "skipped", rating && `${rating} of 5`].filter(Boolean);
              return (
                <li key={i} ref={open ? activeRef : null} className={open ? "bg-rose-50" : ""}>
                  <Result
                    item={item}
                    rank={i + 1}
                    note={state.length > 0 && `You: ${state.join(", ")}`}
                    aria-expanded={open}
                    onClick={() => onActive(open ? null : i)}
                  >
                    <ChevronDown
                      className={`w-4 h-4 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`}
                    />
                  </Result>
                  {open && (
                    <Feedback feedback={feedback[i]} onFeedback={(type, fields) => onFeedback(i, type, fields)} />
                  )}
                </li>
              );
            })}
          </ol>
        </>
      )}
      <div className="flex flex-wrap gap-2">
        <Button onClick={onAskAgain}>Change the request</Button>
        <Button look="secondary" onClick={onOtherKind}>
          Try another kind
        </Button>
      </div>
      <Code call={call} />
    </Panel>
  );
}
