"""
The Super agent: turns a conversation into requests for the trained models, and their answers into words.

It works out which domains a message is about, and keeps the messages that still count, so "by road
instead" changes an earlier request. Models are passed in; nothing here touches the database or the web.
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from columns import label_and_unit
from ParameterDriven import ParameterDrivenRecommender
from understanding import (
    DOMAIN_WORDS, Reading, Table, find_counts, find_domains, has_route, how_well, names_only_goods, read, refers_back, tokens,
)

NOUNS = {
    "logistics_carriers": ("carrier", "carriers"),
    "logistics_lanes": ("lane", "lanes"),
    "logistics_warehouses": ("warehouse", "warehouses"),
    "supply_chain_suppliers": ("supplier", "suppliers"),
    "supply_chain_materials": ("material", "materials"),
    "supply_chain_skus": ("SKU", "SKUs"),
}
MOVING_GOODS = ["logistics_lanes", "logistics_carriers"]  # what "from A to B" is about when nothing else is named
MAX_MESSAGES = 12

ASK_DOMAIN = "What are you looking for? You can also say it all at once, such as “cheap air carrier from Mumbai to Dubai”."
NOTHING_NEW = "I found nothing to look for in that. Tell me what should change, for example “by road instead” or “cheaper”."


@dataclass
class Plan:
    """What to answer: the messages that count and the domains they are about, or a question to ask first."""

    messages: List[str]
    domains: List[str] = field(default_factory=list)
    question: Optional[str] = None


def table_of(model: ParameterDrivenRecommender) -> Table:
    """What someone can ask of a trained model."""
    kinds = {c: model.kinds[c] for c in model.askable}
    return Table(
        kinds,
        {c: model.choices(c) for c, kind in kinds.items() if kind != "number"},
        {c: model.span(c) or (0, 0) for c, kind in kinds.items() if kind == "number"},
        {" ".join(tokens(name)): name for name in model.target_values()},
    )


def make_plan(
    message: str,
    earlier: List[str],
    earlier_domains: List[str],
    chosen: Optional[str],
    table_for: Callable[[str], Optional[Table]],
) -> Plan:
    """
    `earlier` holds the messages this conversation still builds on. A message that names what it is about
    starts afresh, unless it refers back ("and a warehouse there"). `chosen` overrules what a message names.
    """
    named = find_domains(message)
    if has_route(message) and (names_only_goods(message) or not (named or earlier_domains)):
        named = MOVING_GOODS
    follows = bool(earlier) and (not named or refers_back(message))
    messages = [*earlier, message][-MAX_MESSAGES:] if follows else [message]
    domains = [chosen] if chosen else named or earlier_domains or _guess_domains(messages, table_for)
    if not domains:
        return Plan(earlier, question=ASK_DOMAIN)
    if follows and not named and not find_counts(message):
        tables = [t for t in map(table_for, domains) if t]
        if tables and all(read(messages, t).request == read(earlier, t).request for t in tables):
            return Plan(earlier, earlier_domains, question=NOTHING_NEW)
    return Plan(messages, domains)


def _guess_domains(messages: List[str], table_for: Callable[[str], Optional[Table]]) -> List[str]:
    """The domain whose data makes the most sense of the messages, or both when two do equally well."""
    scores = {domain: how_well(read(messages, table)) for domain in DOMAIN_WORDS if (table := table_for(domain))}
    best = max(scores.values(), default=0)
    domains = [domain for domain, score in scores.items() if score == best]
    return domains if best and len(domains) <= 2 else []


# --- Words ---------------------------------------------------------------------------------


def _number(value: float, unit: str = "") -> str:
    text = f"{value:,.0f}" if abs(value) >= 10_000 or value == round(value) else f"{value:,.2f}"
    if unit == "%":
        return text + unit
    return f"{text} {unit.removesuffix('s') if value == 1 else unit}".strip()


def _joined(values: List[str], word: str) -> str:
    """["a", "b", "c"], "or" -> "a, b or c"."""
    return " ".join([", ".join(values[:-1]), word, values[-1]]) if len(values) > 1 else values[0]


def _in_words(value: Any, kind: str, unit: str) -> str:
    if isinstance(value, dict):
        low, high = value.get("min"), value.get("max")
        if low is None or high is None:
            return f"at most {_number(high, unit)}" if low is None else f"at least {_number(low, unit)}"
        return f"{_number(low)} to {_number(high, unit)}"
    values = [str(v) for v in value] if isinstance(value, list) else [str(value)]
    if kind == "number":
        return f"about {_joined(values, 'or')} {unit}".strip()
    return _joined(values, "and" if kind == "list" else "or")


def criteria(reading: Reading, table: Table) -> List[Dict[str, str]]:
    """What was understood, as {"name", "label", "text"}, for the user to check."""
    shown = []
    if reading.like:
        shown.append({"name": "like", "label": "Similar to", "text": reading.like})
    for column, value in reading.wanted.items():
        label, unit = label_and_unit(column)
        shown.append({"name": column, "label": label, "text": _in_words(value, table.kinds.get(column, "choice"), unit)})
    for column, end in reading.prefer.items():
        text = "lowest first" if end == "low" else "highest first"
        shown.append({"name": column, "label": label_and_unit(column)[0], "text": text})
    return shown


def summary(domain: str, reading: Reading, found: List[Dict[str, Any]]) -> str:
    """The answer for one domain in a sentence or two."""
    one, many = NOUNS[domain]
    if not found:
        return f"No {one} in this data matches that."
    best, asked = found[0], bool(reading.wanted or reading.prefer or reading.like)
    if reading.worst:
        return f"{best['title']} ranks lowest of the {many}{' that fit' if asked else ''}."
    if not best["matches_all"]:
        return f"No {one} meets everything you asked for. {best['title']} comes closest."
    text = f"{best['title']} is the best {one}{' for this' if asked else ' overall'}."
    exact = sum(r["matches_all"] for r in found)
    if exact < len(found):
        text += f" Only {exact} of these {len(found)} {'meets' if exact == 1 else 'meet'} everything you asked for."
    return text


def shared_notes(readings: List[Reading]) -> List[str]:
    """What there is to say about the whole message: notes that hold for every domain, and words that mean nothing in any."""
    if not readings:
        return []
    notes = [note for note in readings[0].notes if all(note in reading.notes for reading in readings)]
    unknown = [f"“{word}”" for word in readings[0].unknown if all(word in reading.unknown for reading in readings)]
    if unknown:
        shown = unknown[:4] + ([f"{len(unknown) - 4} more words"] if len(unknown) > 4 else [])
        notes.append(f"{_joined(shown, 'and')} matched nothing in this data, so {'it' if len(unknown) == 1 else 'they'} did not count.")
    return notes


def count(domain: str, reading: Reading, model: ParameterDrivenRecommender) -> str:
    """The answer to "how many ..."."""
    fits, many = model.fits(reading.wanted), NOUNS[domain][1]
    number = int(fits.sum())
    if not reading.wanted:
        return f"There are {number:,} {many} in this data."
    return f"{number or 'None'} of the {len(fits):,} {many} in this data {'fits' if number == 1 else 'fit'} that."


def average(domain: str, reading: Reading, model: ParameterDrivenRecommender) -> str:
    """The answer to "what is the average ..."."""
    many = NOUNS[domain][1]
    if not reading.average_of:
        numbers = [label_and_unit(c)[0].lower() for c in model.askable if model.kinds[c] == "number"]
        return f"I can average these numbers of {many}: {', '.join(dict.fromkeys(numbers))}."
    label, unit = label_and_unit(reading.average_of)
    values = model.numbers_where(reading.average_of, reading.wanted)
    if not len(values):
        return f"No {NOUNS[domain][0]} in this data matches that."
    label = label.lower().removeprefix("average ")
    return (
        f"The average {label} is {_number(values.mean(), unit)}, across {len(values):,} {many}. "
        f"It ranges from {_number(values.min())} to {_number(values.max(), unit)}."
    )
