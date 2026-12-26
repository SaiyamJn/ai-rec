"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, Loader2, Send } from "lucide-react";
import Result from "./Result";
import { Button, Field, Problem } from "./ui";

const FIRST = 3;
const MAX_LENGTH = 2000; // of a message, in characters

function Results({ items, active, onActive, onOpen }) {
  const [all, setAll] = useState(false);
  const shown = all || active >= FIRST ? items : items.slice(0, FIRST);
  return (
    <div className="space-y-3">
      <ol aria-label="Recommendations" className="divide-y divide-slate-200 border-y border-slate-200">
        {shown.map((item, i) => (
          <li key={i} className={i === active ? "bg-rose-50" : ""}>
            <Result
              item={item}
              rank={i + 1}
              disabled={!onActive}
              aria-pressed={i === active}
              onClick={() => onActive(i === active ? null : i)}
            />
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap gap-2">
        {shown.length < items.length && (
          <Button look="secondary" onClick={() => setAll(true)} className="!px-4 !py-2">
            Show all {items.length}
          </Button>
        )}
        <Button look="secondary" Icon={ArrowRight} onClick={onOpen} className="!px-4 !py-2">
          Open in Results
        </Button>
      </div>
    </div>
  );
}

function Answer({ call, ...results }) {
  const { answer_text, criteria, notes, recommendations } = call.body;
  return (
    <div className="space-y-3">
      <p className="text-slate-800 break-words">{answer_text}</p>
      {criteria.length > 0 && (
        <ul aria-label="What the agent understood" className="flex flex-wrap gap-2">
          {criteria.map(({ name, label, text }) => (
            <li
              key={`${name} ${text}`}
              className="min-w-0 px-2.5 py-1 rounded-2xl bg-cyan-50 text-xs font-bold text-cyan-900 break-words"
            >
              {label}: {text}
            </li>
          ))}
        </ul>
      )}
      {notes.map((note) => (
        <p key={note} className="text-amber-800 break-words">
          {note}
        </p>
      ))}
      {recommendations.length > 0 && <Results items={recommendations} {...results} />}
    </div>
  );
}

const Ideas = ({ ideas, onPick }) => (
  <div className="flex flex-wrap gap-2">
    {ideas.map((idea) => (
      <button
        key={idea}
        type="button"
        onClick={() => onPick(idea)}
        className="px-3 py-1.5 rounded-2xl border border-slate-300 bg-white text-left text-xs font-bold text-slate-800 cursor-pointer hover:bg-cyan-50"
      >
        {idea}
      </button>
    ))}
  </div>
);

/** What can be asked, before anything was. */
function Guide({ guide, onPick }) {
  if (guide?.error) return <Problem>{guide.error}</Problem>;
  if (!guide) {
    return (
      <p className="flex items-center gap-2 text-slate-600">
        <Loader2 className="w-4 h-4 animate-spin" /> The agent is looking at the data…
      </p>
    );
  }
  return (
    <>
      <p className="text-slate-600">{guide.about} For example:</p>
      <Ideas ideas={guide.examples} onPick={onPick} />
    </>
  );
}

/** Asks AiREC in plain words. The agent remembers what was said until someone starts over. */
export default function AgentChat({ agent, onOpen }) {
  const { turns, latest, thinking, message, error, active, guide, ask } = agent;
  const logRef = useRef(null);

  // Only the log scrolls: the page keeps the 3D view in sight.
  useEffect(() => {
    const log = logRef.current;
    if (turns.length) log.scrollTo({ top: log.lastElementChild.offsetTop, behavior: "smooth" });
  }, [turns]);
  useEffect(() => {
    const log = logRef.current;
    const picked = log.querySelector("[aria-pressed=true]");
    if (!picked) return;
    const { offsetTop: top, offsetHeight: height } = picked;
    const hidden = top < log.scrollTop || top + height > log.scrollTop + log.clientHeight;
    if (hidden) log.scrollTo({ top: top - (log.clientHeight - height) / 2, behavior: "smooth" });
  }, [active]);

  const submit = (e) => {
    e.preventDefault();
    if (message.trim()) ask(message.trim());
  };

  return (
    <div className="space-y-4">
      <div
        ref={logRef}
        role="log"
        aria-label="Conversation"
        tabIndex={0}
        className="relative max-h-[min(480px,52vh)] pb-6 overflow-y-auto space-y-6 font-third text-sm [mask-image:linear-gradient(#000_calc(100%-1.5rem),transparent)]"
      >
        {turns.length === 0 && (
          <div className="space-y-3">
            <Guide guide={guide} onPick={ask} />
          </div>
        )}
        {turns.map(({ text, call }, i) => (
          <div key={i} className="space-y-4">
            <p className="ml-auto w-fit max-w-[85%] px-4 py-2 rounded-2xl bg-neutral-900 text-white break-words">
              {text}
            </p>
            {call ? (
              <Answer
                call={call}
                active={call === latest ? active : null}
                onActive={call === latest ? agent.setActive : null}
                onOpen={() => onOpen(call)}
              />
            ) : (
              <p className="flex items-center gap-2 text-slate-600">
                <Loader2 className="w-4 h-4 animate-spin" /> Asking AiREC…
              </p>
            )}
            {call && i === turns.length - 1 && <Ideas ideas={call.body.examples} onPick={ask} />}
          </div>
        ))}
      </div>

      {error && error !== guide?.error && <Problem>{error}</Problem>}
      <form onSubmit={submit} className="flex items-end gap-2">
        <div className="flex-1 min-w-0">
          <Field
            label="Your message"
            value={message}
            maxLength={MAX_LENGTH}
            onChange={(e) => agent.setMessage(e.target.value)}
            placeholder={turns.length ? "Such as “cheaper” or “not that one”" : "What are you looking for?"}
            autoComplete="off"
          />
        </div>
        <Button
          type="submit"
          Icon={Send}
          loading={thinking}
          disabled={!message.trim()}
          aria-label="Send"
          className="!py-[15px]"
        />
      </form>
      {turns.length > 0 && (
        <button
          type="button"
          disabled={thinking}
          onClick={agent.startOver}
          className="text-sm font-bold text-cyan-800 underline underline-offset-4 cursor-pointer"
        >
          Start over
        </button>
      )}
    </div>
  );
}
