"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { Loader2, RotateCcw, Send } from "lucide-react";
import { backend } from "@/api";
import RecommendationList from "@/components/RecommendationList";
import { Button, Card, ErrorNote, Field, Input, PageShell, Pill, Select } from "@/components/ui";
import { DOMAIN_GROUPS } from "@/domains";
import { AgentOrb } from "@/scenes";
import { GROUP_COLORS } from "@/scenes/palette";

const DOMAINS = Object.values(DOMAIN_GROUPS).flatMap((group) => group.domains);
const nameOf = (id) => DOMAINS.find((d) => d.id === id).label;
const EXAMPLES = [
  "The best carrier and warehouse to go from Bangalore to Delhi by air",
  "A cold storage warehouse in Mumbai for 500 pallets",
  "Cheap electronics suppliers with low risk",
];
const SHOWN = 3;

const OptionButton = (props) => (
  <button
    type="button"
    {...props}
    className="px-3 py-1.5 rounded-full text-left text-xs font-bold border border-slate-300 bg-white hover:bg-cyan-50 cursor-pointer disabled:opacity-50"
  />
);

const Notes = ({ notes }) =>
  notes.map((note) => (
    <p key={note} className="text-sm text-amber-800">
      {note}
    </p>
  ));

/** The answer for one kind of thing, such as carriers. `color` is what it has in the 3D view, if it is there. */
function Section({ result, color, active, onActive }) {
  const { domain_slug, project_id, summary, criteria, notes, recommendations } = result;
  return (
    <section className="min-w-0 space-y-3">
      <h2 className="flex items-center gap-2 text-xl font-bold font-main text-slate-900">
        {color && <span className="w-3 h-3 rounded-full" style={{ backgroundColor: color }} />}
        {nameOf(domain_slug)}
      </h2>
      <p className="text-slate-800">{summary}</p>
      {criteria.length > 0 && (
        <p className="flex flex-wrap gap-2" aria-label="What was understood">
          {criteria.map(({ name, label, text }) => (
            <Pill key={`${name}${text}`} className="bg-cyan-50 text-cyan-900 !whitespace-normal">
              {label}: {text}
            </Pill>
          ))}
        </p>
      )}
      <Notes notes={notes} />
      {project_id === null && (
        <Link href="/app/domains" className="font-bold text-cyan-800 underline underline-offset-4">
          Train it on the Logistics & supply page
        </Link>
      )}
      {recommendations.length > 0 && (
        <RecommendationList items={recommendations} first={SHOWN} active={active} onActive={onActive} />
      )}
    </section>
  );
}

export default function SuperAgent() {
  const [sessionId, setSessionId] = useState(null);
  const [domain, setDomain] = useState("");
  const [count, setCount] = useState(10);
  const [message, setMessage] = useState("");
  const [talk, setTalk] = useState([]); // { text, answer }, where answer is null until it arrives
  const [active, setActive] = useState(null); // { group, index } of a result of the last answer
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const lastRef = useRef(null);

  const latest = talk.findLast((turn) => turn.answer?.results.length)?.answer;
  const groups = useMemo(
    () =>
      (latest?.results || [])
        .filter((r) => r.recommendations.length)
        .map((r) => ({ id: r.domain_slug, name: nameOf(r.domain_slug), items: r.recommendations })),
    [latest],
  );

  useEffect(() => {
    lastRef.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [talk]);

  const ask = async (text, targetDomain = domain) => {
    setMessage("");
    setError("");
    setActive(null);
    setRunning(true);
    setTalk((t) => [...t, { text, answer: null }]);
    try {
      const answer = await backend("/superagent/v1/chat", {
        method: "POST",
        json: {
          session_id: sessionId || undefined,
          message: text,
          target_domain: targetDomain || undefined,
          n: Number(count) || 10,
        },
      });
      setSessionId(answer.session_id);
      setTalk((t) => [...t.slice(0, -1), { text, answer }]);
    } catch (err) {
      setError(err.message);
      setTalk((t) => t.slice(0, -1));
      setMessage(text); // to try again
    } finally {
      setRunning(false);
    }
  };

  const submit = (e) => {
    e.preventDefault();
    if (message.trim()) ask(message.trim());
  };

  const startOver = () => {
    setTalk([]);
    setActive(null);
    setMessage("");
    setError("");
    setSessionId(null);
  };

  return (
    <PageShell
      title="Ask for recommendations"
      description="Say what you need in plain words. The agent works out what to look for, asks your trained models, and remembers what you said until you start over."
    >
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_340px] gap-8 items-start">
        <aside className="lg:order-last lg:sticky lg:top-6 space-y-4">
          <AgentOrb
            thinking={running}
            groups={groups}
            active={active}
            onActive={setActive}
            className="h-[280px] lg:h-[340px]"
          />
          {groups.length > 0 && (
            <p className="text-sm text-slate-600 font-third">
              The closer to the agent, the better the match: how well a result fits what you asked for, and how good it
              is.
            </p>
          )}
          <div className="grid grid-cols-[1fr_96px] gap-3">
            <Field label="Look for">
              <Select value={domain} onChange={(e) => setDomain(e.target.value)}>
                <option value="">What my message says</option>
                {DOMAINS.map(({ id, label }) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Results">
              <Input type="number" min={1} max={50} value={count} onChange={(e) => setCount(e.target.value)} />
            </Field>
          </div>
        </aside>

        <div className="space-y-6 min-w-0">
          <div role="log" className="space-y-8 font-third text-sm text-slate-800">
            {talk.length === 0 && (
              <div className="space-y-3">
                <p className="text-slate-600">Try one of these:</p>
                <div className="flex flex-wrap gap-2">
                  {EXAMPLES.map((example) => (
                    <OptionButton key={example} onClick={() => ask(example)}>
                      {example}
                    </OptionButton>
                  ))}
                </div>
              </div>
            )}
            {talk.map(({ text, answer }, i) => {
              const last = i === talk.length - 1;
              return (
                <div key={i} ref={last ? lastRef : null} className="space-y-5 scroll-mt-20">
                  <p className="ml-auto w-fit max-w-[85%] px-4 py-2 rounded-2xl bg-slate-900 text-white break-words">
                    {text}
                  </p>
                  {!answer && (
                    <p className="flex items-center gap-2 text-slate-600">
                      <Loader2 className="w-4 h-4 animate-spin" /> Asking your models…
                    </p>
                  )}
                  {answer?.results.length === 0 && <p>{answer.answer_text}</p>}
                  {answer?.notes.length > 0 && <Notes notes={answer.notes} />}
                  {last && answer?.options.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {answer.options.map((option) => (
                        <OptionButton key={option} disabled={running} onClick={() => ask(text, option)}>
                          {nameOf(option)}
                        </OptionButton>
                      ))}
                    </div>
                  )}
                  {answer?.results.length > 0 && (
                    <div className={`grid gap-8 ${answer.results.length > 1 ? "xl:grid-cols-2" : ""}`}>
                      {answer.results.map((result) => {
                        const group = result.domain_slug;
                        const mine = answer === latest;
                        const place = mine && groups.length > 1 ? groups.findIndex((g) => g.id === group) : -1;
                        return (
                          <Section
                            key={group}
                            result={result}
                            color={GROUP_COLORS[place]}
                            active={mine && active?.group === group ? active.index : null}
                            onActive={mine ? (index) => setActive(index === null ? null : { group, index }) : undefined}
                          />
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <Card className="sticky bottom-4 z-20 p-3 space-y-3 !shadow-lg">
            {error && <ErrorNote>{error}</ErrorNote>}
            <form onSubmit={submit} className="flex gap-2">
              <Input
                aria-label="Message"
                value={message}
                maxLength={2000}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={latest ? "Such as “by road instead”" : "What do you need?"}
              />
              <Button type="submit" loading={running} disabled={!message.trim()} Icon={Send} className="max-sm:!px-4">
                <span className="max-sm:sr-only">Send</span>
              </Button>
              {talk.length > 0 && (
                <Button
                  variant="secondary"
                  disabled={running}
                  onClick={startOver}
                  Icon={RotateCcw}
                  className="max-sm:!px-4"
                >
                  <span className="whitespace-nowrap max-sm:sr-only">Start over</span>
                </Button>
              )}
            </form>
          </Card>
        </div>
      </div>
    </PageShell>
  );
}
