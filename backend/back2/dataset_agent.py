"""
The dataset agent: a conversation about one dataset, whatever is in it.

It knows the data only by its columns and values, so it answers "a Hindi comedy under 2 hours" about films the same
way as "diesel cars under 10 lakh" about cars. Like the Super agent it gets its models passed in; nothing here
touches the database or the web.
"""
import re
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

import superagent
from columns import concept_of, label_and_unit, snake, stem
from dynamic_recommender import MLflowRecommenderWrapper
from understanding import Message, Reading, Table, is_language, key, read, tokens
from words import CHANGES, COMPARED, EXAMPLE_TOPICS, MORE, NUMBER_WORDS, OPENERS, PERSON_WORDS, POINTS_BACK, RESETS, SAME_THING, SHOWS, THINGS

NOTHING_NEW = "I found nothing new to go by in that."
MAX_EXAMPLES = 4
MAX_LISTED = 12  # values of a column in one answer

_VERBS = {"show", "read", "ride", "pick", "track", "class", "choice"}  # "show me red ones" does not name a thing
_ANYTHING = {"best", "top", "good", "great", "recommend", "suggest", "something", "anything", "whatever", "surprise", "popular", "favourite",
             "favourites", "favorite", "favorites", "everyone", "everybody", "worst"}
_SAYS_NOTHING = {"id", "ids", "name", "names", "title", "titles", "no", "number", "code", "key", "uuid", "index", "unnamed", "movielens"}
_GENERAL = {"item", "product", "content", "record", "entry", "row", "object", "sku"}
_NOT_A_THING = {"model", "modell", "brand", "make", "label", "type", "description", "text", "value"}
_FAVOURITES = {"popular", "best", "top", "everyone", "everybody", "favourites", "favorites", "trending"}
_ABOUT_THE_FILE = {"data", "dataset", "datasets", "recommendation", "recommendations", "content", "contents", "list", "catalog", "catalogue",
                   "db", "database", "file", "csv", "sample", "test", "demo", "new", "all", "my", "the", "main", "full", "final"}

_PLACES = {"first": 0, "1st": 0, "top": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "last": -1}
_BEFORE_AN_ITEM = ["similar to", "other than", "apart from", "same as", *"like not except but without seen watched played read tried "
                   "own have know bought hate hated dislike disliked skip drop remove ignore forget".split()]

Recommend = Callable[[MLflowRecommenderWrapper, Dict[str, Any]], List[Dict[str, Any]]]


@dataclass(eq=False)
class Dataset:
    """What there is to talk about: a project's models, and what someone can ask of them."""

    table: Table
    nouns: Tuple[str, str]  # what to call one row and several: ("movie", "movies")
    items: Optional[MLflowRecommenderWrapper]  # knows what the items are like
    people: Optional[MLflowRecommenderWrapper]  # knows who likes what

    @cached_property
    def things(self) -> set:
        """Words for what the rows are, as stems. A message with one says what someone wants, not only how it should be."""
        named = {*(THINGS - _VERBS), "something", "anything", *self.table.nouns}
        return {stem(word) for word in named if key([word]) not in self.table.by_key}

    @cached_property
    def about(self) -> str:
        """What can be asked, in a sentence."""
        if not self.items:
            return "This data has ratings only. Say who it is for, or ask what everyone likes best."
        labels = [label_and_unit(column)[0] for column in self.table.kinds]
        labels = [label if label.isupper() else label[:1].lower() + label[1:] for label in labels]
        ways = f"by {superagent.joined(labels[:6], 'and')}" if labels else "for what it should be about"
        return f"You can ask {ways}, or for something like one you know."

    @cached_property
    def examples(self) -> List[str]:
        """Things to ask that this data has an answer to."""
        return _examples(self)


@lru_cache(maxsize=4)
def dataset_of(name: str, items: Optional[MLflowRecommenderWrapper], people: Optional[MLflowRecommenderWrapper]) -> Dataset:
    """`name` is that of the project. At least one of the models is needed; both must be about the same items."""
    table = Table({}, {}, {}, names={" ".join(tokens(title)): title for title in people.titles()} if people else {})
    if items:
        table = replace(superagent.table_of(items.engine), texts=items.engine.words())
    if people:
        table.people = {key(tokens(person)): str(person) for person in people.model.user_ids}
        table.person_words = PERSON_WORDS | {w for w in snake(people.model.ratings.index.name).split("_") if w not in _SAYS_NOTHING}
    columns = [items.id_column, items.title_column] if items else [people.id_column]
    nouns = _nouns(name, [c for c in columns if c])
    table.nouns = set(nouns).union(*(words for words in SAME_THING if words.intersection(nouns)))
    return Dataset(table, nouns, items, people)


@lru_cache(maxsize=4)
def same_items(items: MLflowRecommenderWrapper, people: MLflowRecommenderWrapper) -> bool:
    """Whether ratings are about these items. Two projects of one name can hold different data."""
    rated = {str(item) for item in people.model.item_ids}
    return 2 * len(rated & {*items.title_of, *items.titles()}) >= len(rated)


# --- Names for things ----------------------------------------------------------------------


def _nouns(project: str, columns: List[str]) -> Tuple[str, str]:
    """What to call the rows, from "car_id" or a project called "Used cars"."""
    named = [[w for w in snake(column).split("_") if w not in _SAYS_NOTHING] for column in columns]
    named = [words[0] for words in named if len(words) == 1 and words[0].isalpha() and len(words[0]) > 2 and words[0] not in _NOT_A_THING]
    words = [w for w in snake(project).split("_") if w.isalpha() and w not in _ABOUT_THE_FILE]
    things = [w for w in words if w in THINGS - _GENERAL and (w.endswith("s") or len(words) == 1)]
    sure = [w for w in named if w in THINGS - _GENERAL]
    return _one_and_many(next(iter([*sure, *things, *(w for w in named if w not in _GENERAL), *named]), "option"))


def _one_and_many(word: str) -> Tuple[str, str]:
    if word in ("software", "series", "clothes", "music", "stock", "food"):
        return word, word
    if word.endswith("s") and not word.endswith("ss"):
        one = word[:-1] if word[:-1] in THINGS or not word.endswith("es") else stem(word)
    else:
        one = word
    if re.search(r"[^aeiou]y$", one):
        return one, one[:-1] + "ies"
    return one, one + ("es" if re.search(r"(s|x|z|ch|sh)$", one) else "s")


# --- Examples ------------------------------------------------------------------------------


def _round(number: float) -> str:
    """Two digits are enough for an example: 868317 -> "870,000"."""
    size = 10 ** max(0, len(str(int(abs(number)))) - 2)
    return f"{round(number / size) * size:,.0f}" if abs(number) >= 10 else f"{number:.1f}".removesuffix(".0")


def _limit(dataset: Dataset, column: str) -> str:
    """A limit most people would set for a number: "under 870,000", "after 2010" or "runtime under 110 minutes"."""
    middle = float(np.nanmedian(dataset.items.engine.numbers_where(column)))
    if column in dataset.table.years:
        return f"after {middle:.0f}"
    label, unit = label_and_unit(column)
    concept = concept_of(column)
    side = "over" if concept and concept.better == "high" else "under"
    if concept and concept.name == "cost":
        return f"{side} {_round(middle)}"
    return f"with {label.lower()} {side} {_round(middle)}{'' if unit == '%' else ' '}{unit}".strip()


def _examples(dataset: Dataset) -> List[str]:
    table, many = dataset.table, dataset.nouns[1]
    found = []

    def offer(text: str, understood: Callable[[Reading], bool]) -> bool:
        reading = read([text], table)
        fits = len(found) < MAX_EXAMPLES and understood(reading) and not reading.notes and not reading.unknown
        if fits:
            found.append(text)
        return fits

    # The most common value of the columns people think of first: those with a few dozen short values.
    values = []
    for column, options in table.values.items():
        common = max(options, key=lambda v: table.rows[(column, v)], default="")
        place = re.search(r"country|state|region", snake(column))
        short = re.search(r"[a-z]{3}", common.lower()) and len(common.split()) <= 3
        if 2 < len(options) <= 200 and column not in table.flags and not place and short:
            values.append((column, common))
    numbers = sorted(table.ranges, key=lambda c: (not ({"cost", "duration", "year"} & table.measured[c]), concept_of(c) is None))
    used = set()
    for number in numbers[:4]:
        for column, value in values[:4]:
            text = f"{value} {many} {_limit(dataset, number)}"
            if column not in used and offer(text, lambda r: {column, number} <= r.wanted.keys()):
                used.add(column)
                break
        if used:
            break
    if not values and numbers:
        offer(f"{many.capitalize()} {_limit(dataset, numbers[0])}", lambda r: numbers[0] in r.wanted)
    person = next(iter(table.people.values()), None)
    if person:
        offer(f"Something for {superagent.person_name(person)}", lambda r: r.person == person)
    if dataset.items:
        best = dataset.items.engine.recommend(n=1)[0]["value"]
        offer(f"Something like {best}", lambda r: r.like == best)
    else:
        offer("What does everyone like best?", lambda r: True)
    if dataset.items and dataset.items.engine.prose:
        topic = max(EXAMPLE_TOPICS, key=lambda word: table.texts.get(stem(word), 0))
        offer(f"{many.capitalize()} about {topic}", lambda r: r.about == [topic])
    left = [(c, v) for c, v in values if c not in used]
    for column, value in left or values:
        if offer(f"How many {value} {many} are there?", lambda r: r.asks_count and column in r.wanted):
            break
    if len(left) > 1:
        (a, x), (b, y) = left[:2]
        offer(f"{x}, {y}", lambda r: {a, b} <= r.wanted.keys())
    return found


# --- The conversation ----------------------------------------------------------------------


def _with_names(message: str, shown: List[str], one: str) -> str:
    """A message with the names of the results it points at: "not that one", "more like the second one", "I have seen it"."""

    def name(match: re.Match) -> str:
        place = _PLACES.get((match["place"] or "first").lower(), 0)
        return f'"{shown[place]}"' if place < len(shown) else match[0]

    if not shown:
        return message
    message = re.sub(r"\b(not|none of|hated?|seen|know) (any of )?(these|those|them)\b", "something else", message, flags=re.I)
    after = "|".join(rf"(?<=\b{word} )" for word in _BEFORE_AN_ITEM)
    points = rf"(the (?P<place>{'|'.join(_PLACES)}) one|(that|this) (one|{one})|(it|that|this)(?= already| before| too|\s*[,.!?]|\s*$))"
    alone = r"^(?=(\w+ ){0,2}\w+\W*$)"  # "the second one"
    return re.sub(rf"({alone}|{after}){points}\b", name, message, flags=re.I)


def _starts_afresh(said: Message, alone: Reading, before: Reading, dataset: Dataset) -> bool:
    """Whether a message is a new request, and not a change to the one before it. In doubt it is a change."""
    text = " ".join(said.words)
    more = MORE.intersection(said.words) and alone.wishes == Reading().wishes
    leaves_out = alone.without and alone.wishes == Reading(without=alone.without).wishes
    if more or leaves_out or re.search(rf"\b({'|'.join(CHANGES.split(', '))})\b", text):
        return False
    if not alone.like and re.search(rf"\b({'|'.join(COMPARED.split(', '))})\b(?! than)", text):
        return False
    if said.has("everyone, everybody") or (not dataset.items and _FAVOURITES.intersection(said.words)):
        return True
    if alone.like or (alone.about and before.about) or any(stem(word) in dataset.things for word in said.words):
        return True
    if alone.asks_count or alone.asks_average:
        of_those = re.search(r"\b(how many|number of) (are|of|have|were|do|in|with|from|under|over)\b", text)
        return bool(alone.wanted or alone.about) and not of_those
    wishes = len(alone.wanted) + len(alone.prefer) + len(alone.about)
    replaces = alone.wanted.keys() & before.wanted.keys()
    return wishes > 1 and bool(replaces or said.has(OPENERS)) and not said.has(POINTS_BACK)


def chat(dataset: Dataset, message: str, memory: Dict[str, Any], n: int, recommend: Recommend) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    The answer to a message, and what to remember for the next one. `memory` is what the last answer said to
    remember: the messages that still count, the names it showed, and all that were seen for these messages.
    `recommend` asks a model.
    """
    message = _with_names(message, memory.get("shown", []), dataset.nouns[0])
    table, said, earlier = dataset.table, Message(message), memory.get("messages", [])
    if said.has(RESETS):
        return _question(dataset, "Starting over. What are you looking for?"), {}
    alone, before = read([message], table), read(earlier, table)
    follows = bool(earlier) and not _starts_afresh(said, alone, before, dataset)
    messages = [*earlier, message][-superagent.MAX_MESSAGES:] if follows else [message]
    reading = read(messages, table) if follows else alone
    lists = alone.values_of if not (alone.prefer or alone.like or alone.person or alone.worst or _ANYTHING.intersection(said.words)) else None
    if lists and lists not in alone.wanted:  # "in white", "which colours are there": all of them
        reading = replace(reading, wanted={column: value for column, value in reading.wanted.items() if column != lists})
    notes = superagent.shared_notes([reading])
    n, seen = reading.count or n, []

    asks = any(alone.question)
    if follows and not asks and (reading.wishes, reading.count) == (before.wishes, before.count):
        if MORE.intersection(said.words) and memory.get("seen"):
            messages, seen = earlier, memory["seen"]
            n = next((int(w) if w.isdigit() else NUMBER_WORDS[w] for w in said.words if w.isdigit() or w in NUMBER_WORDS), n)
            n, notes = min(max(n, 1), 50), []
        elif notes or not (SHOWS | MORE).intersection(said.words):
            return _question(dataset, " ".join(notes) or NOTHING_NEW), memory
    elif not follows and not asks and reading.wishes == Reading().wishes:
        if not _ANYTHING.intersection(said.words) and not any(stem(word) in dataset.things for word in said.words):
            return _question(dataset, " ".join(notes) or "Tell me what you are looking for, in your own words."), memory

    answer = {"status": "ok", "notes": notes, "criteria": superagent.criteria(reading, table), "recommendations": [], "examples": []}
    memory = {"messages": messages, "seen": memory.get("seen", []) if follows else []}
    if lists:
        return {**answer, "answer_text": _list_values(dataset, lists, reading)}, memory
    if not dataset.items and reading.asks_count:
        ratings, many = dataset.people.model.ratings, dataset.nouns[1]
        return {**answer, "answer_text": f"There are {ratings.shape[1]:,} {many} in this data, rated by {len(ratings):,} people."}, memory
    if not dataset.items and (reading.like or reading.asks_average):
        return _question(dataset, f"I can't tell what the {dataset.nouns[1]} are like."), memory
    if dataset.items and reading.asks_average:
        return {**answer, "answer_text": superagent.average(dataset.nouns, reading, dataset.items.engine)}, memory
    if dataset.items and reading.asks_count:
        return {**answer, "answer_text": superagent.count(dataset.nouns, reading, dataset.items.engine)}, memory

    found = _find(dataset, reading, n + len(seen), recommend)
    found = [r for r in found if r["title"] not in seen][:n]
    memory["shown"] = [r["title"] for r in found]
    memory["seen"] = [*seen, *memory["shown"]]
    text = _more_in_words(found, dataset.nouns[1]) if seen else _in_words(dataset, reading, found)
    return {**answer, "answer_text": text, "recommendations": found}, memory


def _question(dataset: Dataset, text: str) -> Dict[str, Any]:
    return {
        "status": "clarify", "answer_text": f"{text} {dataset.about}", "notes": [], "criteria": [], "recommendations": [],
        "examples": dataset.examples,
    }


def _only_for_a_person(reading: Reading) -> bool:
    return bool(reading.person) and reading.wishes == Reading(person=reading.person).wishes


def _find(dataset: Dataset, reading: Reading, n: int, recommend: Recommend) -> List[Dict[str, Any]]:
    if not dataset.items or _only_for_a_person(reading):
        found = recommend(dataset.people, {"user_id": reading.person, "n": n + len(reading.without), "freely": True})
        return [{"matches_all": True, **r} for r in found if r["title"] not in reading.without][:n]
    request = {
        "wanted": reading.wanted, "prefer": reading.prefer, "item_title": reading.like, "about": reading.about,
        "without": reading.without, "worst": reading.worst, "n": n, "freely": True,
    }
    if not reading.person:
        return [{"matches_all": True, **r} for r in recommend(dataset.items, request)]
    liked, expected = dataset.people.model.judge(reading.person)
    if np.isnan(liked).all():
        return []  # they know everything
    ids = [str(item) for item in dataset.people.model.item_ids]
    found = recommend(dataset.items, {**request, "taste": dict(zip(ids, liked))})
    expected, (label, unit) = dict(zip(ids, expected)), dataset.people.model.labels["predicted_rating"]
    for r in found:
        if r["item_id"] in expected:
            r["facts"].insert(0, {"name": "predicted_rating", "value": round(float(expected[r["item_id"]]), 1), "label": label, "unit": unit})
    return found


def _in_words(dataset: Dataset, reading: Reading, found: List[Dict[str, Any]]) -> str:
    one = dataset.nouns[0]
    if not found or (dataset.items and not _only_for_a_person(reading)):
        return superagent.summary(dataset.nouns, reading, found)
    if reading.person:
        return f"{found[0]['title']} is the best {one} for {superagent.person_name(reading.person)}, going by what they and people like them rated."
    return f"{found[0]['title']} is the {one} people like best. Say who it is for to get picks for one person."


def _more_in_words(found: List[Dict[str, Any]], many: str) -> str:
    if not found:
        return f"There are no more {many} for this."
    if not any(r["matches_all"] for r in found):
        return "That was everything that meets it all. These come closest."
    return f"Here {'is one' if len(found) == 1 else f'are {len(found)}'} more."


def _list_values(dataset: Dataset, column: str, reading: Reading) -> str:
    """The answer to "which brands are there", among what was asked for before: the most common ones first."""
    engine = dataset.items.engine
    rows = engine.rows_with(column, among=engine.fits(reading.wanted, reading.about, reading.without))
    if not rows:
        return superagent.summary(dataset.nouns, reading, [])
    name = superagent.language_name if is_language(column) else str
    shown = ", ".join(f"{name(value)} ({count:,})" for value, count in list(rows.items())[:MAX_LISTED])
    rest = len(rows) - MAX_LISTED
    return f"{label_and_unit(column)[0]}: {shown}{f' and {rest:,} more' if rest > 0 else ''}."
