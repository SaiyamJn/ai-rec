const NUMBER_STEPS = 4;
const BOUNDS = { low: "At most", high: "At least" };

/** Choices and numbers in turn, with lists such as "cities served" near the front and lowest/highest variants last. */
export function sortFilters(filters) {
  const variant = (f) => /^(min|max)_/.test(f.name);
  const numbers = filters.filter((f) => f.type === "number").sort((a, b) => variant(a) - variant(b));
  const choices = filters.filter((f) => f.type === "choice");
  const others = [...choices.slice(0, 1), ...filters.filter((f) => f.type === "list"), ...choices.slice(1)];
  return Array.from({ length: Math.max(others.length, numbers.length) }, (_, i) => [others[i], numbers[i]])
    .flat()
    .filter(Boolean);
}

/** Rounds to as many decimals as the filter's range calls for. */
export function roundFor({ min, max }, value) {
  const range = max - min;
  return Number(value.toFixed(range > 50 ? 0 : range > 5 ? 1 : 3));
}

/** "12,000", but "1999": four digits are often a year. */
export const plainNumber = (value) => value.toLocaleString(undefined, { useGrouping: "min2" });

/** What a value asks for, in words: "At most 4 days". */
export function inWords({ type, unit, better }, value) {
  if (value === undefined) return "Any";
  if (type !== "number") return [value].flat().join(" and ");
  return `${BOUNDS[better] || "About"} ${plainNumber(value)}${unit === "%" ? "" : " "}${unit}`.trim();
}

/** The value to send to AiREC. Where lower or higher is better, a number is a limit; elsewhere it is a goal. */
export function toRequest({ type, better }, value) {
  if (type !== "number" || !better) return value;
  return better === "low" ? { max: value } : { min: value };
}

/** Where a value lies in its filter's range, from 0 to 1. */
export function levelOf(filter, value) {
  if (filter.type === "number") return (value - filter.min) / (filter.max - filter.min);
  return (filter.values.indexOf(value) + 1) / filter.values.length;
}

/** The value after `value` when stepping through a filter; undefined means "any" and comes last. */
export function nextValue(filter, value) {
  if (filter.type === "choice") return filter.values[value === undefined ? 0 : filter.values.indexOf(value) + 1];
  const step = value === undefined ? 1 : Math.floor(levelOf(filter, value) * NUMBER_STEPS + 0.01) + 1;
  if (step > NUMBER_STEPS) return undefined;
  return roundFor(filter, filter.min + ((filter.max - filter.min) * step) / NUMBER_STEPS);
}
