import Papa from "papaparse";

const SAMPLE_ROWS = 5000;
export const MAX_UPLOAD_MB = 50;

/** Reads the start of a CSV file the way AiREC does. Resolves to { file, columns, rows }. */
export async function readTable(file) {
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) throw new Error(`${file.name} is larger than ${MAX_UPLOAD_MB} MB.`);
  const bytes = await file.arrayBuffer();
  let text;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    text = new TextDecoder("windows-1252").decode(bytes); // saved by Excel
  }
  if (text.startsWith("PK")) throw new Error(`${file.name} is an Excel or zip file. Save it as CSV first.`);
  const header = text.split(/\r?\n/, 1)[0];
  const count = (separator) => header.split(separator).length;
  const delimiter = [",", ";", "\t", "|"].reduce((best, s) => (count(s) > count(best) ? s : best));
  const { data, meta } = Papa.parse(text, { header: true, preview: SAMPLE_ROWS, skipEmptyLines: true, delimiter });
  const columns = (meta.fields || []).filter((name) => name.trim());
  if (columns.length < 2 || !data.length)
    throw new Error(`${file.name} needs a header row, two columns and some rows.`);
  return { file, columns, rows: data };
}

/** "MovieId" -> "movie_id". */
const snake = (name) =>
  name
    .replace(/([a-z0-9])([A-Z])/g, "$1_$2")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");

const PERSON = /user|customer|member|person|people|reviewer|client|player|visitor|account|profile/;
const OTHER_NAMES = /brand|company|maker|manufacturer|author|director|city|country|category|seller|file/;
const TITLE = [
  /^(title|name)$/,
  /(^|_)(title|name)$/,
  /title|name/,
  /^(product|model|movie|film|book|game|car|bike|app|software|item|song|track|course|recipe)$/,
];
const ID = /(^|_)(id|sku|isbn|asin|code|uuid|key)$/;
const RATING = [/rating|stars/, /score|review/, /hours|minutes|count|quantity|qty|plays|purchases|clicks|likes|amount/];
const WHEN = /date|time(?!s)|year/;

const firstMatch = (columns, patterns) => {
  for (const pattern of patterns) {
    const found = columns.find((c) => pattern.test(snake(c)));
    if (found) return found;
  }
  return "";
};
const valuesOf = ({ rows }, column) => rows.map((row) => (row[column] ?? "").trim()).filter(Boolean);
const isNumeric = (values) => values.length > 0 && values.every((v) => Number.isFinite(Number(v)));

function guessTitle({ columns, rows }) {
  const named = columns.filter((c) => !PERSON.test(snake(c)) && !OTHER_NAMES.test(snake(c)));
  const found = firstMatch(named, TITLE);
  if (found) return found;
  // Otherwise the text column with the most different values that is not a description.
  const variety = (column) => {
    const values = valuesOf({ rows }, column);
    const words = values.reduce((sum, v) => sum + v.split(/\s+/).length, 0) / (values.length || 1);
    return isNumeric(values) || words > 8 || ID.test(snake(column)) ? 0 : new Set(values).size;
  };
  return columns.reduce((best, c) => (variety(c) > variety(best) ? c : best));
}

/** The columns both files name the items with: those that share the most values, and are called an id. */
function guessKeys(items, ratings) {
  const keys = items.columns.map((column) => {
    const values = valuesOf(items, column);
    const distinct = new Set(values);
    return { column, distinct, unique: distinct.size > 0.95 * values.length };
  });
  let best = { score: -1, item: "", rated: "" };
  for (const rated of ratings.columns) {
    const name = snake(rated);
    if (PERSON.test(name) || WHEN.test(name)) continue;
    const values = [...new Set(valuesOf(ratings, rated))];
    for (const { column, distinct, unique } of keys) {
      if (!unique) continue;
      const shared = values.filter((v) => distinct.has(v)).length / (values.length || 1);
      const score = shared + (ID.test(name) ? 0.3 : 0) + (ID.test(snake(column)) ? 0.3 : 0);
      if (score > best.score) best = { score, item: column, rated };
    }
  }
  return best;
}

/** What the columns of the files are for: { title, itemId, ratedId, person, rating }, "" where that is unclear. */
export function guessColumns(items, ratings) {
  const title = items ? guessTitle(items) : "";
  if (!ratings) return { title };
  const { columns } = ratings;
  const keys = items && guessKeys(items, ratings);
  const person = columns.find((c) => PERSON.test(snake(c)) && c !== keys?.rated) || "";
  const free = columns.filter((c) => c !== person && !WHEN.test(snake(c)));
  const ratedId = keys?.rated || firstMatch(free, [ID, ...TITLE]);
  const numbers = free.filter((c) => c !== ratedId && isNumeric(valuesOf(ratings, c)));
  return { title, itemId: keys?.item || "", ratedId, person, rating: firstMatch(numbers, RATING) || numbers[0] || "" };
}

/** The uploads that train every kind of model the files are good for, the main one first. */
export function toUploads(name, items, ratings, columns) {
  const upload = (extra) => {
    const form = new FormData();
    form.append("project_name", name);
    if (items) {
      const { title, itemId } = columns;
      form.append("content_file", items.file);
      form.append(
        "content_schema_json",
        JSON.stringify({ item_title: title, target_column: title, ...(ratings && { item_id: itemId }) }),
      );
    }
    if (ratings) {
      const { person, ratedId, rating } = columns;
      form.append("interaction_file", ratings.file);
      form.append(
        "interaction_schema_json",
        JSON.stringify({ item_id: ratedId, rating, ...(person && { user_id: person }) }),
      );
    }
    for (const [key, value] of Object.entries(extra)) form.append(key, value);
    return form;
  };
  const both = items && ratings;
  return [upload({}), ...(both && columns.person ? [upload({ model_type: "collaborative" })] : [])];
}
