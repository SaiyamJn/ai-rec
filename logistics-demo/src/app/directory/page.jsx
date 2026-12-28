"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence } from "framer-motion";
import Offer from "@/components/Offer";
import { Choices, Empty, Field, PageTitle, Panel, Select, TextButton } from "@/components/ui";
import { catalogue } from "@/lib/airec";
import { meets } from "@/lib/ask";
import { desk, has, keyOf, setBrowse, purposeOf } from "@/lib/desk";
import { list, readable, SHOW } from "@/lib/show";
import { useValue } from "@/lib/store";

const PAGE = 12;
const TABS = Object.fromEntries(Object.entries(SHOW).map(([id, { title, Icon }]) => [id, { label: title, Icon }]));

/** The values that a column has, in order. */
const valuesOf = (rows, column) => [...new Set(rows.flatMap((row) => list(row[column])))].sort();

function Cards({ domain, rows, log }) {
  const [shown, setShown] = useState(PAGE);
  const router = useRouter();
  if (!rows.length) {
    return (
      <Empty>
        <p>Nothing here meets that.</p>
      </Empty>
    );
  }
  return (
    <div className="@container space-y-4">
      <ul className="grid items-start gap-2.5 @xl:grid-cols-2">
        <AnimatePresence initial={false} mode="popLayout">
          {rows.slice(0, shown).map((row) => {
            const purpose = purposeOf(domain, row);
            const run = () => {
              purpose.start();
              router.push(purpose.href);
            };
            return (
              <Offer
                key={keyOf(domain, row)}
                {...{ domain, row, log }}
                action={purpose && { label: purpose.label, on: true, run }}
              />
            );
          })}
        </AnimatePresence>
      </ul>
      <p className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
        {Math.min(shown, rows.length)} of {rows.length.toLocaleString("en-US")}
        {shown < rows.length && <TextButton onClick={() => setShown(shown + PAGE)}>Show more</TextButton>}
      </p>
    </div>
  );
}

export default function Directory() {
  const { browse, log } = useValue(desk);
  const { domain, filters } = browse;
  const all = useValue(catalogue)?.[domain];
  const [search, setSearch] = useState("");
  const { facets, name, line, title } = SHOW[domain];

  const options = useMemo(() => {
    const rows = [...(all?.values() || [])];
    return Object.keys(SHOW[domain].facets).map((column) => [column, valuesOf(rows, column)]);
  }, [all, domain]);

  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const set = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
  const rows = [...(all?.values() || [])].filter((row) => {
    const text = `${name(row)} ${line(row)} ${keyOf(domain, row)}`.toLowerCase();
    return (
      meets(row, set) && words.every((word) => text.includes(word)) && !has(log, "hide", domain, keyOf(domain, row))
    );
  });

  return (
    <>
      <PageTitle title="Directory">
        Look around. What you filter, open, save and hide changes what is recommended.
      </PageTitle>
      <Panel className="max-lg:order-3">
        <div className="space-y-5">
          <Choices
            label="Look for"
            options={TABS}
            current={domain}
            onChange={(id) => {
              setSearch("");
              setBrowse({ domain: id, filters: {} });
            }}
          />
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Field
              label="Name"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={`Search ${title.toLowerCase()}`}
            />
            {options.map(([column, values]) => (
              <Select
                key={column}
                label={facets[column]}
                value={filters[column] || ""}
                onChange={(e) => setBrowse({ filters: { ...filters, [column]: e.target.value } })}
              >
                <option value="">Any</option>
                {values.map((value) => (
                  <option key={value} value={value}>
                    {readable(value)}
                  </option>
                ))}
              </Select>
            ))}
          </div>
        </div>
      </Panel>
      <div className="max-lg:order-5">
        {all && <Cards key={JSON.stringify([domain, set, search])} {...{ domain, rows, log }} />}
      </div>
    </>
  );
}
