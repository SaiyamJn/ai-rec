"use client";

import { useState } from "react";
import { FileSpreadsheet, Loader2, UploadCloud, X } from "lucide-react";
import { readable } from "@/lib/kinds";
import { guessColumns, readTable, toUploads } from "@/lib/table";
import { Button, Field, Problem, Select } from "./ui";

const FILES = [
  {
    id: "items",
    title: "Items",
    text: "One row per movie, car, app or anything else.",
    columns: [
      { key: "title", label: "Name of the item" },
      { key: "itemId", label: "Item ID", needs: "ratings" },
    ],
  },
  {
    id: "ratings",
    title: "Ratings",
    text: "One row per person and item: a rating, hours, purchases…",
    columns: [
      { key: "person", label: "Person", optionalWith: "items" },
      { key: "ratedId", label: "Item ID" },
      { key: "rating", label: "Rating or amount" },
    ],
  },
];

function FileBox({ title, text, table, onFile, onRemove, children }) {
  const [over, setOver] = useState(false);
  const drop = (e) => {
    e.preventDefault();
    setOver(false);
    if (e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]);
  };
  if (table) {
    return (
      <div className="min-w-0 rounded-2xl border border-slate-200 shadow-sm p-4 space-y-3">
        <div className="flex items-start gap-3">
          <FileSpreadsheet className="w-5 h-5 mt-0.5 shrink-0 text-rose-600" />
          <p className="flex-1 min-w-0 text-sm">
            <b className="block truncate text-slate-900">{table.file.name}</b>
            <span className="text-slate-600">
              {title}, {table.columns.length} columns
            </span>
          </p>
          <button
            type="button"
            aria-label={`Remove ${table.file.name}`}
            onClick={onRemove}
            className="p-1 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">{children}</div>
      </div>
    );
  }
  return (
    <label
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`flex items-center gap-4 rounded-2xl border-2 border-dashed p-4 cursor-pointer transition-colors focus-within:border-cyan-600 ${
        over ? "border-rose-500 bg-rose-50" : "border-slate-300 hover:border-cyan-500"
      }`}
    >
      <UploadCloud className="w-6 h-6 shrink-0 text-cyan-700" />
      <span className="min-w-0 text-sm">
        <b className="block text-slate-900">{title}</b>
        <span className="text-slate-600">{text}</span>
      </span>
      <input
        type="file"
        aria-label={`${title} file`}
        accept=".csv,.tsv,.txt,text/csv"
        onChange={(e) => e.target.files[0] && onFile(e.target.files[0])}
        className="sr-only"
      />
    </label>
  );
}

/** Trains a model on the customer's own files. Which columns are what is guessed, and can be corrected. */
export default function UploadForm({ training, onUpload }) {
  const [tables, setTables] = useState({});
  const [name, setName] = useState(null);
  const [picked, setPicked] = useState({});
  const [guessed, setGuessed] = useState({});
  const [error, setError] = useState("");

  const setTable = (id, table) => {
    const next = { ...tables, [id]: table };
    setTables(next);
    setGuessed(next.items || next.ratings ? guessColumns(next.items, next.ratings) : {});
    setPicked({});
    setError("");
  };
  const choose = async (id, file) => {
    try {
      setTable(id, await readTable(file));
    } catch (e) {
      setError(e.message);
    }
  };

  if (training && training.status !== "failed") {
    return (
      <p role="status" className="flex items-center gap-3 rounded-2xl bg-cyan-50 px-4 py-5 text-sm text-cyan-950">
        <Loader2 className="w-5 h-5 shrink-0 animate-spin" />
        {training.status === "uploading"
          ? `Sending ${training.name} to AiREC…`
          : `AiREC is training on ${training.name}. You can ask for recommendations as soon as it is done.`}
      </p>
    );
  }

  const { items, ratings } = tables;
  const main = items || ratings;
  const columns = { ...guessed, ...picked };
  const title = name ?? (main ? readable(main.file.name.replace(/\.\w+$/, "")) : "");
  const submit = (e) => {
    e.preventDefault();
    onUpload(title.trim(), toUploads(title.trim(), items, ratings, columns));
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="text-sm text-slate-600">
        Movies, cars, software, anything in a CSV file with a header row. Give items, ratings or both.
      </p>
      {FILES.map((file) => (
        <FileBox
          key={file.id}
          title={file.title}
          text={file.text}
          table={tables[file.id]}
          onFile={(chosen) => choose(file.id, chosen)}
          onRemove={() => setTable(file.id, undefined)}
        >
          {file.columns
            .filter(({ needs }) => !needs || tables[needs])
            .map(({ key, label, optionalWith }) => (
              <Select
                key={key}
                label={label}
                required={!tables[optionalWith]}
                value={columns[key] || ""}
                onChange={(e) => setPicked({ ...picked, [key]: e.target.value })}
              >
                <option value="">{tables[optionalWith] ? "None" : "Select a column…"}</option>
                {tables[file.id]?.columns.map((column) => (
                  <option key={column}>{column}</option>
                ))}
              </Select>
            ))}
        </FileBox>
      ))}
      {main && (
        <Field label="Call it" required value={title} maxLength={80} onChange={(e) => setName(e.target.value)} />
      )}
      {(error || training?.error) && <Problem>{error || training.error}</Problem>}
      <Button type="submit" Icon={UploadCloud} disabled={!main}>
        {main ? "Upload and train" : "Choose a file"}
      </Button>
    </form>
  );
}
