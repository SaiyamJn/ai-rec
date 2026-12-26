"""
Reads requests written in plain words, such as "best carrier and a cold warehouse from Bangalore to Delhi by
air, under 3 days" or "funny Hindi films from the 90s, like Andaz Apna Apna but shorter".

`find_domains` says which prebuilt domain a conversation is about. `read` turns it into requirements and
preferences for one table. It knows a table only by its columns and values, so it works for any uploaded data.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from functools import cached_property, lru_cache
from itertools import accumulate, pairwise, takewhile
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Set, Tuple

from columns import concept_of, is_blank, plain, snake, stem
from places import AREAS, CITY_COUNTRY, COUNTRY_NAMES, OTHER_NAMES
from words import (
    ABOUT, ADDS, AFTER, AFTER_A_NO, ASKS_VALUES, AT_LEAST, AT_MOST, BEFORE, BETTER, CHANGES, COMPARED, CONCEPT_WORDS, CONVERSIONS,
    CURRENCY, DECADES, DOMAIN_WORDS, EXCEPT, FILLER, HAD, LANGUAGES, LESS_OF, LIKE, LIKED, MEASURES, MORE_OF, NEGATIONS, NUMBER_WORDS,
    OBJECT_WORDS, OR_LESS, OR_MORE, ORDERS, PASSED_OVER, PERSON_WORDS, PREFERENCES, REFERS_BACK, REGION_WORDS, SAID_FOR, SAME_FLAG, SAME_VALUE,
    SAYS_MORE_BEFORE_A_THING, SHIPPING_TALK, STRICTLY, THINGS, TIME_UNITS, TIMES, UNDO, UNIT_NAMES, UNITS, WEAK_VALUES,
)

MAX_PHRASE = 8  # words of a value or a name
FEW = 0.02  # a word like "laptops" only tells things apart when at least this share of the names has it

_TIGHT_UNITS = "|".join(sorted((u for u in {*UNITS, *TIMES} if u.isalpha()), key=len, reverse=True))


def tokens(text: Any) -> List[str]:
    """Lower-case words, numbers and symbols: "C-TPAT, 1,500kg" -> ["c", "tpat", "1500", "kg"]."""
    text = re.sub(r"(?<=\d),(?=(?:\d{2,3},)*\d{3}\b)", "", plain(str(text)))
    text = re.sub(r"(\d0)['’]s\b", r"\1s", re.sub(r"n['’]t\b", " not", text))
    text = re.sub(r"['’](s|d|m|ll|re|ve)\b", "", text)
    text = re.sub(rf"(\d)({_TIGHT_UNITS})\b", r"\1 \2", text)
    text = re.sub(r"(\d) ?([a-z]*)\+", r"\1 \2 plus ", re.sub(r"(\d)\+\s*([a-z]+)", r"\1 \2 plus ", text))  # "5+ seats", "8 gb+"
    text = re.sub(r"(?<=[\dk])\s?[-–—]\s?(?=\d)", " to ", text)
    return re.findall(r"\d+(?:\.\d+)?(?![a-z\d])|[^\W_]+|[%$€£₹]|[<>]=?", text)


@lru_cache(maxsize=None)
def phrases(text: str) -> List[List[str]]:
    return [tokens(p) for p in text.split(", ")]


def _all_words(*texts: str) -> Set[str]:
    return {word for text in texts for word in re.findall(r"\w+", text)}


_COMMON_WORDS = FILLER | set(UNITS) | set(TIMES) | set(NUMBER_WORDS) | _all_words(
    AT_MOST, AT_LEAST, BEFORE, AFTER, ABOUT, OR_LESS, OR_MORE, CHANGES, COMPARED, LIKE, LIKED
)
# Words with a meaning of their own, which never describe what someone is looking for ...
QUIET_WORDS = _COMMON_WORDS | _all_words(*(ways for *_, ways in PREFERENCES), *CONCEPT_WORDS.values())
# ... and all words that need no correcting.
KNOWN_WORDS = QUIET_WORDS | _all_words(*DOMAIN_WORDS.values(), *(o for _, o in SAME_VALUE), *(o for _, o in SAME_FLAG))


def typos_between(a: str, b: str) -> int:
    """Letters to add, drop, change or swap with their neighbour to turn one word into the other."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(rows[-1][j] + 1, row[-1] + 1, rows[-1][j - 1] + (x != y)))
            if i > 1 and j > 1 and x == b[j - 2] and y == a[i - 2]:
                row[-1] = min(row[-1], rows[-2][j - 2] + 1)
        rows.append(row)
    return rows[-1][-1]


def misspelled(word: str, names: Iterable[str], allowed: Optional[int] = None) -> Optional[str]:
    """The name a word was probably meant to be: one typo off, or two in a long word."""
    allowed = allowed or (1 if len(word) <= 6 else 2)
    close = [(typos_between(word, n), n) for n in names if n[:1] == word[0] and abs(len(n) - len(word)) <= allowed]
    best = min(close, default=(9, None))
    return best[1] if best[0] <= allowed else None


def key(words: Iterable[str]) -> str:
    """What different ways to write the same have in common: "Sci-Fi", "sci fi" and "scifi", or "comedies" and "Comedy"."""
    return "".join(stem(word) for word in words if word != "and")


def is_language(column: str) -> bool:
    return bool({"language", "languages", "lang"} & set(snake(column).split("_")))


class Message:
    """The words of one message, and which of them are already understood."""

    def __init__(self, text: str):
        said = re.sub(r"\bnothing\b", "not", re.sub(EXCEPT, "except", re.sub(r"\bnothing but\b", "only", text, flags=re.I), flags=re.I), flags=re.I)
        clauses = [tokens(clause) for clause in re.split(r"[,;.!?]\s", said)]
        self.words = [word for clause in clauses for word in clause]
        self.starts = set(accumulate(map(len, clauses)))  # the words right after a comma or a full stop
        self.used = [False] * len(self.words)
        # Short codes such as "IN" or "US" are only codes when typed in capitals.
        self.codes = set() if text.isupper() else {w.lower() for w in re.findall(r"\b[A-Z]{2}\b", text)}
        self.names = set() if text.isupper() else {w.lower() for w in re.findall(r"\b[A-Z][a-z]+", text)}
        self.quoted = {word for name in re.findall(r'"([^"]+)"', text) for word in tokens(name)}
        self.refused: Set[int] = set()  # where the things that are not wanted end

    def clause(self, i: int) -> Tuple[int, int]:
        """Where the part between commas that a word is in starts and ends."""
        return max((s for s in self.starts if s <= i), default=0), min((s for s in self.starts if s > i), default=len(self.words))

    def find(self, phrase: List[str]) -> Iterable[int]:
        """Where a phrase starts, ignoring words that are taken."""
        for i in range(len(self.words) - len(phrase) + 1):
            if self.words[i:i + len(phrase)] == phrase and not any(self.used[i:i + len(phrase)]):
                yield i

    def has(self, text: str) -> bool:
        return any(True for phrase in phrases(text) for _ in self.find(phrase))

    def take(self, start: int, count: int = 1):
        for i in range(max(start, 0), min(start + count, len(self.used))):
            self.used[i] = True

    def take_all(self, options: List[List[str]]) -> List[int]:
        """Takes every occurrence of any of the phrases, longest first. Returns where they were."""
        found = []
        for phrase in sorted(options, key=len, reverse=True):
            for i in list(self.find(phrase)):
                self.take(i, len(phrase))
                found.append(i)
        return sorted(found)

    def ends_with(self, end: int, options: List[List[str]]) -> int:
        """Length of the longest of the phrases that ends right before `end`, or 0."""
        return max((len(p) for p in options if end >= len(p) and self.words[end - len(p):end] == p), default=0)

    def starts_with(self, start: int, options: List[List[str]]) -> int:
        return max((len(p) for p in options if self.words[start:start + len(p)] == p), default=0)

    def is_negated(self, start: int) -> bool:
        for i in range(start - 1, max(start - 6, -1), -1):
            word, after = self.words[i:i + 2]
            if i + 1 in self.starts or (word == "no" and after in AFTER_A_NO):
                return False  # "no, show me comedies"
            if word in NEGATIONS:
                return True
            if word not in PASSED_OVER:
                return False
        return False

    def refuses(self, start: int, end: int, listed: bool = True) -> bool:
        """
        Whether what these words name is not wanted, because of a word before them or because the thing before them
        is not: "no horror, thriller or war". `listed` is whether that thing is of the same sort.
        """
        before, after = "".join(self.words[max(start - 1, 0):start]), "".join(self.words[end:end + 1])
        goes_on = start - 1 in self.refused if before in ("or", "nor", "and") else (
            listed and start in self.refused & self.starts and after in ("or", "nor"))
        if goes_on or self.is_negated(start):
            self.refused.add(end)
            return True
        return False


@dataclass
class Table:
    """What a request can be matched with."""

    kinds: Dict[str, str]  # column someone can ask for: "number", "choice" or "list"
    values: Dict[str, List[str]]  # of the columns that are not numbers
    ranges: Dict[str, Tuple[float, float]]  # lowest and highest value of the numeric ones
    names: Dict[str, str] = field(default_factory=dict)  # what can be recommended, by its words: "wh del 004" -> "WH-DEL-004"
    rows: Dict[Tuple[str, str], int] = field(default_factory=dict)  # (column, value) -> how many rows have it
    steps: Dict[str, List[float]] = field(default_factory=dict)  # the values of numeric columns with only a few
    texts: Dict[str, int] = field(default_factory=dict)  # how many names and descriptions have a word. Empty: they are not searched
    people: Dict[str, str] = field(default_factory=dict)  # who can be recommended to, by key
    nouns: Set[str] = field(default_factory=set)  # what the rows are called: "movie", "movies", "film", "films"
    person_words: Set[str] = field(default_factory=lambda: PERSON_WORDS)  # and what the people are

    @cached_property
    def quiet(self) -> Set[str]:
        """The words that do not describe what someone is looking for. Fewer when names and descriptions are searched too."""
        if not self.texts:
            return QUIET_WORDS
        measured = set().union(*self.measured.values())
        concepts = (words for concept, words in CONCEPT_WORDS.items() if concept in measured)
        ways = (way for *_, ways in PREFERENCES for way in ways.split(", ") if " " not in way)
        return (_COMMON_WORDS - SHIPPING_TALK) | _all_words(*concepts, *ways) | THINGS | self.nouns

    @cached_property
    def column_words(self) -> Set[str]:
        return {word for column in self.kinds for word in _name_words(column)}

    @cached_property
    def expected(self) -> Set[str]:
        """The words that need no remark when nothing was made of them."""
        return self.quiet | self.column_words | self.value_words if self.texts else self.vocabulary

    @cached_property
    def value_words(self) -> Set[str]:
        return {word for column, options in self.values.items() if not _geography(column) for v in options for word in tokens(v)}

    @cached_property
    def vocabulary(self) -> Set[str]:
        """Every word that means something here, besides places."""
        return KNOWN_WORDS.union(self.column_words, self.value_words, THINGS | self.nouns if self.texts else ())

    @cached_property
    def spellings(self) -> Dict[Tuple[str, int], List[str]]:
        """The vocabulary by first letter and length, to look for typos."""
        found: Dict[Tuple[str, int], List[str]] = {}
        for word in sorted(self.vocabulary):
            if len(word) >= 5:
                found.setdefault((word[0], len(word)), []).append(word)
        return found

    @cached_property
    def flags(self) -> List[str]:
        """The columns that say yes or no."""
        return [c for c, options in self.values.items() if _is_flag(options)] + [c for c, steps in self.steps.items() if steps == [0, 1]]

    @cached_property
    def by_key(self) -> Dict[str, List[Tuple[str, str]]]:
        """The (column, value) pairs a phrase stands for. What a value is called comes before other words for it."""
        texts = {c: options for c, options in self.values.items() if not _geography(c) and c not in self.flags}
        found: Dict[str, List[Tuple[str, str]]] = {}
        for column, options in texts.items():
            for value in options:
                found.setdefault(key(tokens(value)), []).append((column, value))
        others: Dict[str, List[Tuple[str, str]]] = {}
        for column, options in texts.items():
            known = {key(tokens(value)): value for value in options}
            meanings = SAME_VALUE
            if is_language(column):
                meanings = meanings + [(code, f"{code}, {names}") for code, names in LANGUAGES.items()]
            for names, ways in meanings:
                for value in dict.fromkeys(known[k] for name in names.split(", ") if (k := key(tokens(name))) in known):
                    for way in phrases(ways):
                        others.setdefault(key(way), []).append((column, value))
        found.pop("", None)
        for way, pairs in others.items():
            taken = {column for column, _ in found.get(way, [])}
            found[way] = found.get(way, []) + [p for p in dict.fromkeys(pairs) if p[0] not in taken]
        return found

    @cached_property
    def by_part(self) -> Dict[str, Dict[str, List[str]]]:
        """The values of several words that contain a word, by column: "nolan" -> {"director": ["Christopher Nolan"]}."""
        found: Dict[str, Dict[str, List[str]]] = {}
        for column, options in self.values.items():
            if _geography(column) or column in self.flags or re.search(r"(^|_)(ids?|codes?|no|skus?)$", snake(column)):
                continue
            for value in options:
                parts = tokens(value)
                for part in {stem(p) for p in parts} | {key(two) for two in pairwise(parts)} if len(parts) > 1 else ():
                    found.setdefault(part, {}).setdefault(column, []).append(value)
        return found

    @cached_property
    def spelled(self) -> Dict[str, str]:
        """What can be recommended, also by its name without an article or what is in brackets: "Heat (1995)" is "heat"."""
        found = dict(self.names)
        for name in self.names.values():
            short = re.sub(r"\s*[(\[].*$", "", name)
            for way in (short, re.sub(r"^(the|an?)\s+", "", short, flags=re.IGNORECASE)):
                found.setdefault(" ".join(tokens(way)), name)
        found.pop("", None)
        return found

    @cached_property
    def titles(self) -> Dict[str, str]:
        """The same by key, for "the dark knights"."""
        found: Dict[str, str] = {}
        for words, name in self.spelled.items():
            found.setdefault(key(words.split()), name)
        found.pop("", None)
        return found

    def title(self, words: List[str]) -> Optional[str]:
        """The item with this name. "Alien" is not "Aliens" when there are both."""
        return self.spelled.get(" ".join(words)) or self.titles.get(key(words))

    @cached_property
    def common(self) -> Set[str]:
        """The words many names have, as stems: "laptop" in a shop that sells everything."""
        rows = Counter(word for name in self.names for word in {stem(w) for w in name.split()})
        return {word for word, count in rows.items() if count > FEW * len(self.names)}

    @cached_property
    def years(self) -> List[str]:
        """The columns that hold years. The one that says how old a thing is comes first."""
        dated = r"year|(^|_)(date|released?|since|founded|established|built|launch|launched|expiry)(_|$)"
        later = r"expir|regist|insur|purchas|join|updat|birth|sold|added"
        found = [c for c, (low, high) in self.ranges.items() if 1000 < high <= 2100 and (low >= 1800 or re.search(dated, snake(c)))]
        return sorted(found, key=lambda c: bool(re.search(later, snake(c))))

    @cached_property
    def measured(self) -> Dict[str, Set[str]]:
        """What each column measures: "cost", "duration" and so on."""
        found = {}
        for column in self.kinds:
            name, concept = snake(column), concept_of(column)
            what = {measure for measure, pattern in MEASURES.items() if re.search(pattern, name)}
            if re.search(r"average|avg|mean", name):
                what.discard("popularity")  # "vote_average" is a rating, but "vote_count" is not
            if concept and not (what & {"popularity"} and concept.name in ("rating", "quality")):
                what.add(concept.name)
            elif "mileage" in name and column in self.ranges:
                what.add("wear" if self.ranges[column][1] > 500 else "efficiency")
            found[column] = {"year"} if column in self.years else what
        return found

    @cached_property
    def measured_words(self) -> Set[str]:
        """The words in the names of the numeric columns, as stems."""
        return {stem(part) for column in self.ranges for part in snake(column).split("_")}

    @cached_property
    def places(self) -> Dict[str, "Place"]:
        """The places a message can name."""
        names: Dict[str, Place] = {" ".join(tokens(c)): ("city", c) for c in CITY_COUNTRY}
        names.update({" ".join(tokens(o)): ("city", c) for o, c in OTHER_NAMES.items()})
        names.update({n: ("country", code) for code, listed in COUNTRY_NAMES.items() for n in listed if n not in names})
        names.update({n: ("area", n) for n in AREAS})
        kinds = {column: (_geography(column) or (None,))[0] for column in self.values}
        for column in sorted(self.values, key=lambda c: kinds[c] == "city"):  # last, for "Delhi" is a city before it is a state
            kind, options = kinds[column], self.values[column]
            if kind == "city":
                names.update({" ".join(tokens(v)): ("city", v) for v in options})
            elif kind == "region":
                names.update({" ".join(tokens(v)): ("region", v) for v in options})
                names.update({w: ("region", r) for w, r in REGION_WORDS.items() if r in map(str.lower, options)})
            elif kind == "country":  # those of the data itself, which COUNTRY_NAMES may not have
                for value in options:
                    if len(value) > 3:  # "IN" is a code, not the word "in"
                        names.setdefault(" ".join(tokens(value)), ("country", value))
        names.pop("", None)
        return names


@dataclass
class Reading:
    """What a conversation asks of one table."""

    wanted: Dict[str, Any] = field(default_factory=dict)
    prefer: Dict[str, str] = field(default_factory=dict)
    like: Optional[str] = None  # the name of an item to find similar ones for
    about: List[str] = field(default_factory=list)  # words to look for in names and descriptions
    without: List[str] = field(default_factory=list)  # names of items to leave out, and words they should not mention
    person: Optional[str] = None  # who the recommendations are for
    worst: bool = False
    asks_average: bool = False
    average_of: Optional[str] = None  # the column whose average is asked for
    asks_count: bool = False  # "how many warehouses ..."
    values_of: Optional[str] = None  # the column whose values are asked for, as in "which brands are there"
    count: Optional[int] = None  # how many results were asked for last
    notes: List[str] = field(default_factory=list)
    unknown: List[str] = field(default_factory=list)  # words of the last message that mean nothing here

    @property
    def wishes(self) -> Tuple:
        """What should be found."""
        return (self.wanted, self.prefer, self.like, self.about, self.without, self.person, self.worst)

    @property
    def question(self) -> Tuple:
        """What to tell about it, instead of finding it."""
        return (self.asks_average, self.average_of, self.asks_count, self.values_of)

    @property
    def request(self) -> Tuple:
        """Everything that changes the answer."""
        return self.wishes + self.question


# --- What the conversation is about --------------------------------------------------------


def find_domains(text: str) -> List[str]:
    """The domains a message names, in the order it names them."""
    message, found, objects = Message(text), {}, {}
    for domain, names in DOMAIN_WORDS.items():
        for i in message.take_all(phrases(names)):
            place = objects if message.words[i] in OBJECT_WORDS else found
            place[domain] = min(i, place.get(domain, i))
    known = {name: domain for domain, names in DOMAIN_WORDS.items() for name in names.split(", ") if len(name) >= 7}
    for i, word in enumerate(message.words):  # "warehose", "carriar"
        if not message.used[i] and len(word) >= 6 and word not in FILLER and (match := misspelled(word, known)):
            found.setdefault(known[match], i)
    for domain, i in objects.items():
        while i and message.words[i - 1] in ("the", "a", "an", "best", "good", "top", "some", "cheap", "cheapest"):
            i -= 1
        if domain not in found and (not found or message.words[max(0, i - 1)] in ("and", "plus", "or")):
            found[domain] = i
    return sorted(found, key=found.get)


def names_only_goods(text: str) -> bool:
    """Whether the only things named are goods, as in "send my products from Bangalore to Delhi"."""
    named = {w for w in tokens(text) if any(w in names.split(", ") for names in DOMAIN_WORDS.values())}
    return bool(named) and named <= OBJECT_WORDS


def has_route(text: str) -> bool:
    places = _find_places(Message(text), Table({}, {}, {}), [])
    return bool(places.get("from") and places.get("to"))


def refers_back(text: str) -> bool:
    """Whether a message builds on what was said before: "and a warehouse there"."""
    return Message(text).has(REFERS_BACK)


class Count(NamedTuple):
    number: int
    at: int  # which word says so
    domain: Optional[str]  # None: not for one domain in particular


def find_counts(text: str) -> List[Count]:
    """How many results a message asks for, as in "top 5" or "3 carriers and 2 warehouses"."""
    words, found = tokens(text), []
    things = dict.fromkeys(THINGS) | {w: domain for domain, names in DOMAIN_WORDS.items() for w in names.split(", ")}
    for i, word in enumerate(words):
        number = _small_number(word)
        after = words[i + 1:i + 4]
        limit = i > 0 and words[i - 1] in ("under", "over", "within", "than", "least")
        if not 1 <= number <= 50 or limit or (after and (after[0] in UNITS or after[0] in TIMES)):
            continue
        ranked = i > 0 and words[i - 1] in ("top", "best", "worst", "cheapest", "fastest", "bottom", "first", "me", "show", "give", "list")
        thing = next((w for w in after if w in things), None)
        if (ranked or thing) and (word.isdigit() or number > 1):
            found.append(Count(number, i, things.get(thing)))
    return found


def asks_how_many(words: List[str], table: Table) -> bool:
    """Whether words ask for a number of things: "how many warehouses are in Delhi", but not "how many days"."""
    return any(
        words[i:i + 2] in (["how", "many"], ["number", "of"])
        and words[i + 2:i + 3] and words[i + 2] not in UNITS and not _numeric_column(words[i + 2:i + 3], table)
        for i in range(len(words))
    )


def _small_number(word: str) -> int:
    return int(word) if word.isdigit() else NUMBER_WORDS.get(word, 0)


def _column_to_list(message: Message, table: Table, others: bool) -> Optional[str]:
    """
    The column whose values are asked for: "which brands are there" or "list all genres". When the message is also
    about `others`, only next to "which": "which brands have red shoes", but not "all brands of red shoes".
    """
    if not ASKS_VALUES & set(message.words):
        return None
    said = {w for word, used in zip(message.words, message.used) if not used for w in (word, stem(word))}
    names = {column: [stem(w) for w in words] for column in table.values if (words := _name_words(column))}
    named = [c for c, name in names.items() if said.issuperset(name) or (name[-1] in said and name[-1] not in FILLER)]
    if others:
        asked = {stem(w) for before, w in zip(message.words, message.words[1:]) if before in ("which", "what")}
        named = [c for c in named if asked.intersection(names[c])]
    return max(named, key=lambda c: len(said.intersection(names[c])), default=None)


def count_for(domain: str, conversation: List[str], default: int) -> int:
    """How many results to give for a domain: what the conversation asked for last, or else `default`."""
    for text in reversed(conversation):
        if counts := find_counts(text):
            by_domain = {c.domain: c.number for c in counts}
            return by_domain.get(domain) or by_domain.get(None) or (counts[0].number if len(counts) == 1 else default)
    return default


# --- Places --------------------------------------------------------------------------------

Place = Tuple[str, str]  # ("city", "Delhi"), ("country", "IN"), ("region", "north") or ("area", "europe")
FROM_WORDS, TO_WORDS = {"from", "leaving", "between", "ex"}, {"to", "into", "towards", "reaching", "till", "until"}
NOT_THERE = "not"  # the role of places something should not be in


def _geography(column: str) -> Optional[Tuple[str, Optional[str]]]:
    """("city", "from") for "origin_city", ("country", None) for "country", None for columns that are not places."""
    parts = set(snake(column).split("_"))
    kind = next((k for k, names in (("city", {"city", "cities"}), ("country", {"country", "countries"}),
                                    ("region", {"region", "regions", "state"})) if parts & names), None)
    if not kind:
        return None
    if parts & {"origin", "source", "from", "pickup", "departure"}:
        return kind, "from"
    return kind, "to" if parts & {"dest", "destination", "to", "arrival"} else None


def _find_places(message: Message, table: Table, notes: List[str]) -> Dict[Optional[str], List[Place]]:
    """The places a message names, by role: "from", "to", NOT_THERE or None for a plain "in Delhi"."""
    names = table.places
    single = [n for n in names if " " not in n and len(n) >= 5]

    found: List[Tuple[int, int, Place]] = []  # start, end, place
    i, words = 0, message.words
    while i < len(words):
        size, place = 0, None
        for n in (3, 2, 1):
            if " ".join(words[i:i + n]) in names and not any(message.used[i:i + n]):
                size, place = min(n, len(words) - i), names[" ".join(words[i:i + n])]
                break
        code = words[i].upper()
        if not place and words[i] in message.codes and code in COUNTRY_NAMES and code not in ("NO", "IS"):
            size, place = 1, ("country", code)
        if not place and len(words[i]) >= 4 and words[i].isalpha() and not message.used[i] and words[i] not in table.vocabulary:
            before, after = words[i - 1] if i else "", words[i + 1:i + 2]
            follows = bool(found) and found[-1][1] in (i, i - 1)  # right after a place, or "Delhi and ..."
            if before in FROM_WORDS | TO_WORDS | {"in", "near", "at", "around"} or after == ["to"] or follows:
                meant = misspelled(words[i], single) if len(words[i]) >= 5 and stem(words[i]) not in table.texts else None
                if meant:
                    size, place = 1, names[meant]
                    notes.append(f"Read “{words[i]}” as {place[1] if place[0] == 'city' else meant.title()}.")
                elif not table.texts and (before == "from" or words[i] in message.names and before in ("to", "in", "near", "at")):
                    notes.append(f"I don't know the place “{words[i].title()}”, so it did not count.")
                    message.take(i)
        if place:
            message.take(i, size)
            found.append((i, i + size, place))
        i += max(size, 1)

    roles: Dict[Optional[str], List[Place]] = {}
    previous_end, previous_role = -1, None
    for k, (start, end, place) in enumerate(found):
        before = [w for w in words[max(0, start - 3):start] if w not in ("the", "city", "of", "port", "our", "my")]
        joined = words[end:found[k + 1][0]] if k + 1 < len(found) else None
        role = None
        if message.refuses(start, end):
            role = NOT_THERE
        elif before and before[-1] in FROM_WORDS:
            role = "from"
        elif before and before[-1] in TO_WORDS:
            role = "to"
        elif start == previous_end or words[previous_end:start] in (["and"], ["to"]):
            role = "to" if previous_role == "from" and words[previous_end:start] else previous_role
        elif joined == ["to"] or (joined == [] and place[0] == "city" and found[k + 1][2][0] == "city"):
            role = "from"
        if role is None and k and start == previous_end and place[0] == "city":
            role = "to"
        roles.setdefault(role, []).append(place)
        previous_end, previous_role = end, role
    return roles


def _apply_places(places: Dict[Optional[str], List[Place]], table: Table, reading: Reading):
    if not any(places.values()):
        return
    columns: Dict[Optional[str], Dict[str, str]] = {}  # role -> kind of place -> column
    for column in table.kinds:
        where = _geography(column)
        if where and column in table.values:
            columns.setdefault(where[1], {}).setdefault(where[0], column)
    plain, ends = places.get(None, []), [*places.get("from", []), *places.get("to", [])]
    if not columns:
        named = " and ".join(dict.fromkeys(_place_name(*p) for listed in places.values() for p in listed))
        reading.notes.append(f"This data does not say where things are, so {named} did not count.")
    elif "from" in columns or "to" in columns:
        # A plain "in India" means both ends; a single city is where it starts.
        for role in ("from", "to"):
            own = places.get(role) or [p for p in plain if p[0] != "city" or (role == "from" and not places.get("to"))]
            _match_places(own, columns.get(role, {}), table, reading)
    elif ends and table.kinds.get(columns[None].get("city")) == "list":
        # The cities a carrier serves: it must serve both ends. A country named apart from them is its own.
        _match_places([*ends, *(p for p in plain if p[0] == "city")], columns[None], table, reading)
        _match_places([p for p in plain if p[0] != "city"], columns[None], table, reading)
    else:
        # Something that stands still is wanted in the place named for it, or else at either end of the route.
        _match_places(plain or ends, columns[None], table, reading)
    if columns and places.get(NOT_THERE):
        _match_places(places[NOT_THERE], columns.get(None, {}), table, reading, refused=True)


def _place_name(kind: str, name: str) -> str:
    return COUNTRY_NAMES[name][0].title() if kind == "country" and name in COUNTRY_NAMES else name if name[:1].isupper() else name.title()


def _match_places(places: List[Place], columns: Dict[str, str], table: Table, reading: Reading, refused: bool = False):
    """Turns places into requirements on the most precise column that knows them, and notes which ones do not count."""

    def value_of(kind: str, *names: str) -> List[str]:
        options = {key(tokens(v)): v for v in table.values.get(columns.get(kind), [])}
        return [options[k] for k in (key(tokens(n)) for n in names) if k in options][:1]

    cities = {name: value for kind, name in places if kind == "city" for value in value_of("city", name)}
    in_countries = {CITY_COUNTRY.get(name) for name in cities}
    matched: Dict[str, List[str]] = {}
    for kind, name in dict.fromkeys(places):
        shown = _place_name(kind, name)
        if kind == "region" or name in cities:
            column, values = kind, value_of(kind, name)
        else:
            codes = AREAS[name] if kind == "area" else [CITY_COUNTRY.get(name)] if kind == "city" else [name]
            if cities and kind != "city":
                if not in_countries & set(codes):  # "Delhi, India" is one place, "Delhi to Germany" is not
                    reading.notes.append(f"{shown} did not count. Name a city there instead.")
                continue
            column = "country"
            values = [] if cities else [v for code in codes if code for v in value_of("country", code, *COUNTRY_NAMES.get(code, []))]
            if kind == "city" and values:
                missing = f"{shown} is not in this data" if columns.get("city") else "This data does not name cities"
                reading.notes.append(f"{missing}, so all of {_place_name('country', codes[0])} counts.")
        if not values:
            reading.notes.append(f"{shown} is not in this data, so it did not count.")
        matched.setdefault(column, []).extend(v for v in values if v not in matched.get(column, []))
    for kind, values in matched.items():
        if values:
            column, no = columns[kind], []
            if refused:
                values, no = [v for v in _parts(reading.wanted.get(column))[0] if v not in values], values
                if values and table.kinds[column] != "list":
                    no = []  # "in Delhi, not Mumbai": in Delhi says it all
            # A thing can be from several countries, but nobody means all of Europe at once.
            either = kind != "city" and table.kinds[column] == "list"
            reading.wanted[column] = _wish(values, no, either, table.kinds[column])


# --- Items and people ----------------------------------------------------------------------


def _read_name(message: Message, table: Table, reading: Reading):
    """An item to find similar ones for, as in "alternatives to WH-DEL-004" or "I loved Inception", and items to leave out."""
    if not table.names:
        return
    words = message.words
    had = [(i + len(p), True) for p in phrases(HAD) for i in message.find(p) if not message.is_negated(i)]
    for start, is_known in [*had, *((i + 1, False) for i, word in enumerate(words) if word in NEGATIONS)]:
        while found := _name_after(message, start, table, loosely=False):
            at, size, name = found
            topic = size == 1 and words[at] not in message.names | message.quoted and table.texts.get(stem(words[at]), 0) > 2
            if not is_known and (topic or (table.texts and words[at - 1] == "about")):
                break  # "no zombies" is about more than the one film called that
            message.take(at, size)
            message.refused.add(at + size)
            reading.without.append(name)
            reading.like = None if reading.like == name else reading.like
            start = at + size + (words[at + size:at + size + 1] in (["or"], ["nor"], ["and"]))
    alike, liked = [], []
    for i, size in ((i, len(p)) for p in phrases(LIKE) for i in message.find(p)):
        verb = words[i] == "like" and i and words[i - 1] in ("would", "i", "we", "you", "they", "feel", "look", "looks", "people")
        (liked if verb else alike).append(i + size)
    liked += [i + len(p) for p in phrases(LIKED) for i in message.find(p)]
    for start in [*sorted(alike), *sorted(liked)]:
        found = _name_after(message, start, table, loosely=start in alike)
        if found and not message.is_negated(found[0]):
            at, size, reading.like = found
            message.take(at, size)
            also = _name_at(message, at + size + 1, table, loosely=False) if words[at + size:at + size + 1] in (["and"], ["or"]) else None
            if also:
                message.take(at + size + 1, also[0])
                reading.notes.append(f"I compare with one at a time, so “{also[1]}” did not count.")
            return
    # Only a name, or a name somewhere next to "similar".
    whole = words if table.title(words) else [w for w in words if w not in THINGS]
    name = table.title(whole)
    topic = len(whole) == 1 and table.texts.get(stem(whole[0]), 0) > 2  # "batman" is more than the one film called that
    if name and not topic and key(whole) not in table.by_key and not table.quiet.issuperset(whole):
        reading.like = name
        message.take(0, len(words))
    elif alike:
        for size in range(min(len(words), MAX_PHRASE), 1, -1):
            for start in range(len(words) - size + 1):
                name = table.title(words[start:start + size])
                if name and not table.quiet.issuperset(words[start:start + size]):
                    message.take(start, size)
                    reading.like = name
                    return


def _name_after(message: Message, start: int, table: Table, loosely: bool) -> Optional[Tuple[int, int, str]]:
    """The first item named from a word on, where its name starts and how many words it takes: "like the movie Heat"."""
    for at in range(start, start + 4):
        if found := _name_at(message, at, table, loosely):
            return at, *found
        if message.words[at:at + 1] and message.words[at] not in THINGS | PASSED_OVER:
            break
    return None


def _name_at(message: Message, start: int, table: Table, loosely: bool) -> Optional[Tuple[int, str]]:
    """The item whose name starts at a word, and how many words it takes. `loosely` also finds "harry potter" and "incepton"."""
    words = message.words[start:start + MAX_PHRASE + 4]
    plain = [size for size in range(len(words), 0, -1) if size > 1 or not _is_ordinary(words[0], message, table)]
    for size in plain:
        name = table.title(words[:size])
        if name and (loosely or {*words[:size]} <= {*tokens(name)}):  # "love stories" is not the film Love Story
            return size, name
    if not loosely or not words or words[0] in PASSED_OVER | {"to"}:
        return None
    for size in (size for size in plain if size <= 5):
        begins = " ".join(words[:size]) + " "
        if len(begins) > 4 and (longer := [name for known, name in table.names.items() if known.startswith(begins)]):
            return size, min(longer, key=len)
    for size in plain:
        said = key(words[:size])
        if len(said) >= 5 and not set(words[:size]) & table.quiet and (meant := misspelled(said, table.titles)):
            return size, table.titles[meant]
    return None


def _is_ordinary(word: str, message: Message, table: Table) -> bool:
    """Whether a word says something by itself, so that it is probably not the name of an item."""
    return word not in message.quoted and (key([word]) in table.by_key or (word not in message.names and word in table.quiet))


def _read_person(message: Message, table: Table, reading: Reading):
    """Who it is for, as in "something for user 12"."""
    words = message.words
    for size in range(min(len(words), 5), 0, -1):
        for start in range(len(words) - size + 1):
            person = table.people.get(key(words[start:start + size]))
            called = start and (words[start - 1] in table.person_words or (words[start - 1] == "for" and start + size == len(words)))
            called = called or size == len(words)
            # A "12" anywhere is a number, and a bare word such as "action" is not somebody.
            if person and (called or (any(w[0].isdigit() for w in words[start:start + size]) and not words[start].isdigit())):
                message.take(start, size)
                reading.person = person
                return
    for start, word in enumerate(words[:-1]):
        if (table.texts or table.people) and word in table.person_words and any(c.isdigit() for c in words[start + 1]):
            message.take(start, 2)
            unknown = f"I don't know the person “{words[start + 1]}”" if table.people else "This data does not say who likes what"
            reading.notes.append(f"{unknown}, so nothing is picked for them in particular.")
            reading.person = None


# --- Values --------------------------------------------------------------------------------


def _name_words(column: str) -> List[str]:
    skip = {"is", "has", "available", "capable", "required", "controlled", "type", "level", "typical", "base", "id", "ids", "per"}
    return [w for w in snake(column).split("_") if w not in skip]


def _fix_typos(message: Message, table: Table, notes: List[str]) -> bool:
    """Reads "hazrdous" as hazardous. Only one letter may be off, or ordinary words would turn into others."""
    fixed = False
    for i, word in enumerate(message.words):
        if message.used[i] or len(word) < 5 or not word.isalpha() or word in table.vocabulary or stem(word) in table.texts:
            continue
        near = (known for size in (0, -1, 1) for known in table.spellings.get((word[0], len(word) + size), []))
        meant = misspelled(word, near, allowed=1)
        if meant:
            message.words[i], fixed = meant, True
            if word in message.names:
                message.names.add(meant)
            if meant not in FILLER and meant.rstrip("s") != word.rstrip("s"):
                notes.append(f"Read “{word}” as {meant}.")
    return fixed


def _is_flag(options: List[str]) -> bool:
    return bool(options) and {v.lower() for v in options} <= {"y", "n", "yes", "no", "true", "false"}


def _read_pairs(text: str, table: Table, reading: Reading) -> str:
    """Takes out "column=value" pairs and returns the rest of the text."""
    columns = {snake(c): c for c in table.kinds}

    def use(match):
        column = columns.get(snake(match[1]))
        if column:
            reading.wanted[column] = match[2].strip().strip("\"'")
        else:
            reading.notes.append(f"There is no “{match[1]}” in this data.")
        return " "

    return re.sub(r"\b([A-Za-z_]\w*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s,;]+(?:\s+(?![\w ]+=)[^\s,;=]+(?=\s*(?:[,;]|$)))*)", use, text)


def _read_flags(message: Message, table: Table, reading: Reading):
    for column in table.flags:
        name = _name_words(column)
        said = [[w] for w in name if len(w) > 3 and w not in KNOWN_WORDS] + [name]
        said += [p for words, others in SAME_FLAG if set(words.split(", ")) & set(name) for p in phrases(others)]
        start = next((i for phrase in sorted(said, key=len, reverse=True) if phrase for i in message.find(phrase)), None)
        if start is None:
            continue
        wants_no = message.is_negated(start)
        if column in table.steps:
            reading.wanted[column] = {"min": 0 if wants_no else 1, "max": 0 if wants_no else 1}
        else:
            options = table.values[column]
            reading.wanted[column] = next(v for v in options if (v.lower() in ("n", "no", "false")) == wants_no or len(options) == 1)
    for column, steps in table.steps.items():  # "with parking", where a column says how many places there are
        if steps[0] == 0 and column not in table.flags and not concept_of(column) and all(step == int(step) for step in steps):
            for i in message.find(_name_words(column)):
                if i and message.words[i - 1] in ("with", "has", "have", "having", "and", "no", "without", "need", "needs", "includes", "including"):
                    reading.wanted[column] = {"max": 0} if message.is_negated(i) else {"min": 1}
                    message.take(i, len(_name_words(column)))
                    break


def _read_free(message: Message, table: Table, reading: Reading):
    """ "free" is a price, where something costs nothing. "Free shipping" is not."""
    for i in message.find(["free"]):
        column = next((c for c, (low, _) in table.ranges.items() if low == 0 and "cost" in table.measured[c]), None)
        if column and "".join(message.words[i + 1:i + 2]) not in ("shipping", "delivery", "returns", "trial", "cancellation", "time"):
            reading.wanted[column] = {"max": 0}
            message.take(i)
            break


class Hit(NamedTuple):
    """Words of a message that name one or more values of a column."""

    start: int
    end: int
    column: str
    values: List[str]


def _pick_column(found: Dict[str, List[str]], message: Message, start: int, end: int, table: Table) -> Optional[str]:
    """The column a phrase is about when several have it: the one the words next to it name, or else the one with the most rows."""
    words = message.words
    beside = {stem(w) for w in words[max(0, start - 1):start] + words[end:end + 1]}
    near = {stem(w) for w in words[max(0, start - 3):start] + words[end:end + 2]}
    word = words[start] if end - start == 1 else ""
    weak = word and word not in message.codes and (len(word) < 3 or word in WEAK_VALUES | _GLUE or word.isdigit())
    best, best_score = None, (-1, -1)
    for column, values in found.items():
        name = {stem(w) for w in _name_words(column)}
        said = {stem(w) for part in snake(column).split("_") for w in SAID_FOR.get(part, "").split()}
        if weak and not beside & name:
            continue
        score = (bool(near & (name | said)), sum(table.rows.get((column, value), 0) for value in values))
        if score > best_score:
            best, best_score = column, score
    return best


def _find_values(message: Message, table: Table) -> List[Hit]:
    """The values a message names, the longest phrases first, and then the parts of names: "nolan"."""
    words, hits = message.words, []

    def use(start: int, end: int, column: str, values: List[str]):
        message.take(start, end - start)
        hits.append(Hit(start, end, column, values))

    for size in range(min(len(words), MAX_PHRASE), 0, -1):
        for start in range(len(words) - size + 1):
            end = start + size
            pairs = None if "and" in (words[start], words[end - 1]) else table.by_key.get(key(words[start:end]))
            if not pairs or any(message.used[start:end]) or (size == 1 and _names_a_column(message, start, table)):
                continue
            found: Dict[str, List[str]] = {}
            for column, value in pairs:
                found.setdefault(column, []).append(value)
            column = _pick_column(found, message, start, end, table)
            if column:
                use(start, end, column, found[column])

    for start, word in enumerate(words):
        if message.used[start] or word in KNOWN_WORDS or not word[0].isalpha() or (len(word) < 3 and word.isalpha()):
            continue
        for size in (2, 1):  # "wi fi" is part of "Free WiFi"
            end = start + size
            found = table.by_part.get(key(words[start:end])) if end <= len(words) and not any(message.used[start:end]) else None
            column = found and _pick_column(found, message, start, end, table)
            if not column or (word in table.nouns and not _tells_kinds_apart(column, table)):
                continue  # "crime films" are not all "Film-Noir"
            rows = sum(table.rows.get((column, value), 0) for value in found[column])
            if word not in message.names and table.texts.get(stem(word), 0) > rows:
                break  # an ordinary word that is also part of somebody's name
            values = found[column]
            while end < len(words) and not message.used[end]:  # "leonardo dicaprio" is more precise than "leonardo"
                closer = [v for v in values if stem(words[end]) in map(stem, tokens(v))]
                if not closer:
                    break
                values, end = closer, end + 1
            use(start, end, column, values)
            break
    return hits


def _tells_kinds_apart(column: str, table: Table) -> bool:
    """Whether a column says what a row is, as in "Movie" and "TV Show"."""
    options = table.values[column]
    return table.kinds[column] == "choice" and len(options) <= 3 and any(value.lower() in THINGS for value in options)


def _names_a_column(message: Message, at: int, table: Table) -> bool:
    """Whether a word that is also a value means a column here: "in the city of Pune", where a car is called City."""
    word, words = message.words[at], message.words
    if word in message.names or not any(word in snake(column).split("_") for column in table.kinds):
        return False
    return words[at + 1:at + 2] == ["of"] or (at > 0 and words[at - 1] in ("the", "which", "what", "any", "each", "every", "same", "a"))


def _parts(wish: Any) -> Tuple[List[str], List[str], bool]:
    """The chosen and the refused values of a requirement on a text column, and whether one of the chosen is enough."""
    if isinstance(wish, dict):
        return wish.get("any") or wish.get("all") or [], wish.get("not") or [], "any" in wish
    return [] if wish is None else wish if isinstance(wish, list) else [wish], [], False


def _wish(chosen: List[str], refused: List[str], either: bool, kind: str) -> Any:
    """The opposite of _parts, in the form the engine takes."""
    if not refused and not (either and kind == "list" and len(chosen) > 1):
        return chosen if len(chosen) > 1 else chosen[0]
    wish = {"any" if either or kind != "list" else "all": chosen} if chosen else {}
    return {**wish, "not": refused} if refused else wish


def _apply_values(hits: List[Hit], message: Message, table: Table, reading: Reading, adds: bool):
    """Turns the values a message names into requirements, next to or instead of what was asked for before."""
    chosen: Dict[str, List[Hit]] = {}
    refused: Dict[str, List[Hit]] = {}
    for hit in sorted(hits):
        if message.words[max(0, hit.start - 1):hit.start] and message.words[hit.start - 1] in UNDO - {"any"}:
            reading.wanted.pop(hit.column, None)
        elif message.refuses(hit.start, hit.end, listed=hit.column in refused):
            refused.setdefault(hit.column, []).append(hit)
        else:
            chosen.setdefault(hit.column, []).append(hit)
    for column in dict.fromkeys([*chosen, *refused]):
        own = chosen.get(column, [])
        before, refused_before, either_before = _parts(reading.wanted.get(column))
        either = any(len(hit.values) > 1 for hit in own) or any("or" in message.words[a.end:b.start] for a, b in pairwise(own))
        values = [v for hit in own for v in hit.values]
        if not own or adds:
            values, either = [*before, *values], either or either_before
        no = [v for hit in refused.get(column, []) for v in hit.values]
        no = [v for v in dict.fromkeys([*refused_before, *no]) if v not in [v for hit in own for v in hit.values]]
        values = [v for v in dict.fromkeys(values) if v not in no]
        if values and table.kinds[column] != "list":
            no = []  # one value per row: asking for it leaves the others out anyway
        if values or no:
            reading.wanted[column] = _wish(values, no, either, table.kinds[column])


# --- Numbers -------------------------------------------------------------------------------


_LINKS = {"in", "of", "to", "at", "by", "for", "and", "is", "no"}  # in names such as "size_in", they do not say what it is


def _numeric_column(words: List[str], table: Table, unit: Optional[str] = None, number: Optional[float] = None) -> Optional[str]:
    """The numeric column that a few words from a message are about, if any."""
    said = {stem(w) for w in words}
    best, best_score = None, 0.0
    for column, kind in table.kinds.items():
        if kind != "number":
            continue
        parts = snake(column).split("_")
        if unit and (not UNIT_NAMES[unit] & set(parts) or any(f"per_{name}" in snake(column) for name in UNIT_NAMES[unit])):
            continue
        measures = table.measured[column]
        about = {stem(w) for measure in measures for w in CONCEPT_WORDS.get(measure, "").split()}
        score = len(said & {stem(p) for p in parts if p not in _LINKS}) + (1.5 if said & about else 0)
        if unit:
            score += 1 + (0.5 if "speed" in measures else 0)
        if score and number is not None:
            low, high = table.ranges[column]
            score += 0.6 if low <= number <= high else 0
        if score > best_score:
            best, best_score = column, score
    return best


def _number_at(words: List[str], i: int) -> Optional[Tuple[float, float, int]]:
    """A number at this place, such as "5 lakh" or "two hours": its digits, what they count, and where it ends."""
    word, after = "".join(words[i:i + 1]), "".join(words[i + 1:i + 2])
    if re.fullmatch(r"\d+(\.\d+)?", word):
        number = float(word)
    elif word in NUMBER_WORDS and (after in TIMES or after in UNITS):
        number = float(NUMBER_WORDS[word])
    else:
        return None
    return (number, TIMES[after], i + 2) if after in TIMES else (number, 1, i + 1)


def _read_decades(message: Message, table: Table, reading: Reading):
    """ "the 90s", "since the 1980s"."""
    for i, word in enumerate(DECADES.get(word, word) for word in message.words):
        if message.used[i] or not table.years or not re.fullmatch(r"(\d0|(1[89]|20)\d0)s", word):
            continue
        first = int(word[:-1])
        if first < 100:
            first += 2000 if first <= date.today().year % 100 else 1900
        start = i - 1 if i and message.words[i - 1] == "the" else i
        since, before, after = (message.ends_with(start, phrases(ways)) for ways in ("since, from", BEFORE, AFTER))
        onwards = message.starts_with(i + 1, phrases(OR_MORE))
        column = _year_column(message.words[max(0, i - 4):i + 4], table)
        if before:
            reading.wanted[column] = {"max": first - 1}
        elif after:
            reading.wanted[column] = {"min": first + 10}
        elif onwards or (since and message.words[start - 1] == "since"):
            reading.wanted[column] = {"min": first}
        else:
            reading.wanted[column] = {"min": first, "max": first + 9}
        message.take(i)


def _year_column(near: List[str], table: Table) -> str:
    """The column with years that the words near a year name, or else the one that says how old things are."""
    said = {stem(w)[:6] for w in near}
    return max(table.years, key=lambda c: len(said & {stem(p)[:6] for p in snake(c).split("_") if p not in ("year", "date")}))


_JOINS = {"with", "and", "but", "or"}  # what is said on the other side of these is about something else
_SMALL = {"to", "the", "a", "an", "of", "is", "are", "be", "at", "for", "has", "have", "having", "that", "costs"}


def _beside(message: Message, places: Iterable[int], claimed: Set[int], table: Table) -> List[str]:
    """The few words next to a number, going away from it, that can say what it is about."""
    found = []
    for i in places:
        word = message.words[i]
        if message.used[i] or i in claimed or word in _JOINS or word[0].isdigit() or len(found) == 3:
            break
        if word in THINGS and stem(word) not in table.measured_words:
            break  # "best rated laptop under 60000" is not about the rating
        if word not in _SMALL:
            found.append(word)
    return found


def _column_for(
    number: float, message: Message, begin: int, start: int, end: int, claimed: Set[int], limited: bool, dated: bool, table: Table
) -> Tuple[Optional[str], float]:
    """
    The column a number is about, and what to multiply it by to get that column's unit. It stands from `start` to
    `end`, after a limit such as "under" that begins at `begin`. `claimed`: words that say what other numbers are.
    `limited`: words say that it is about something; `dated`: they fit a year.
    """
    words = message.words
    first, last = message.clause(start)  # the 2000 in "after 2000, best rated" is not a rating
    lead = _beside(message, range(begin - 1, first - 1, -1), claimed, table)
    tail = _beside(message, range(end, last), claimed, table)
    unit = UNITS.get("".join(words[end:end + 1]))
    if not unit and words[max(0, start - 1):start] == ["for"]:  # "a game for 2"
        if column := _numeric_column([], table, "persons", number):
            return column, 1
    if unit:
        if column := _numeric_column([*lead, *tail], table, unit, number):
            return column, 1
        for (said, held), times in CONVERSIONS.items():
            if said == unit and (column := _numeric_column([*lead, *tail], table, held, number * times)):
                return column, times
        timed = [c for c in table.ranges if "duration" in table.measured[c]] if unit in TIME_UNITS else []
        if timed:  # its name gives no unit, so take the one that makes the number fit the column best
            column = min(timed, key=lambda c: "total" not in snake(c))
            low, high = table.ranges[column]

            def off(times: float) -> float:
                fitted = min(max(number * times, low), high)
                return abs(math.log(fitted / (number * times))) if fitted > 0 and number else 0

            ways = [1 if unit == held else CONVERSIONS.get((unit, held)) for held in ("minutes", "seconds", "hours", "ms")]
            return column, min(filter(None, ways), key=off)
    money = any(w in CURRENCY for w in words[start:end + 1])
    named = _numeric_column([*lead, *tail, *words[start:start + 1]], table, None, number)
    if table.years and not unit and not money and number == int(number):
        low, high = min(table.ranges[c][0] for c in table.years), max(table.ranges[c][1] for c in table.years)
        others = named and named not in table.years and number <= 10 * table.ranges[named][1]
        if 1800 <= number <= 2100 and low - 50 <= number <= high + 50 and dated and not others:
            return _year_column([*lead, *tail], table), 1
    possible = [c for c, (low, high) in table.ranges.items() if low <= number <= high * 1.5 and c not in table.years]
    priced = [c for c in possible if "cost" in table.measured[c]]
    if named and priced and number > 10 * table.ranges[named][1]:
        return priced[0], 1  # "best mileage under 500000" is a price
    if named or unit or not (limited or money):
        return named, 1
    # Only "under 2000": a price, or else the only number that can be so high.
    priced = priced or ([] if possible else [c for c in table.ranges if "cost" in table.measured[c]])
    return (priced or possible)[0] if priced or len(possible) == 1 else None, 1


def _read_numbers(message: Message, table: Table, reading: Reading):
    words = message.words
    limits = [("max", AT_MOST), ("min", AT_LEAST), ("before", BEFORE), ("after", AFTER), ("about", ABOUT)]
    claimed: Set[int] = set()  # the words that name a column for a number: "16 GB ram under 50000"
    i = 0
    while i < len(words):
        found = None if message.used[i] else _number_at(words, i)
        if not found:
            i += 1
            continue
        digits, times, end = found
        start = i
        while start and words[start - 1] in CURRENCY:
            start -= 1
        size, limit = max(((message.ends_with(start, phrases(ways)), limit) for limit, ways in limits), key=lambda x: x[0])
        limit = limit if size else ""
        dated = limit not in ("max", "min") or words[start - 1] in ("since", "from", "till", "until", "to")
        begin = start - size

        upper = None
        joint = "".join(words[end:end + 1])
        joined = joint == "to" or (joint == "or" and not limit) or (joint == "and" and begin > 0 and words[begin - 1] == "between")
        other = next((k for k in range(end + 1, len(words)) if words[k] not in CURRENCY), len(words))
        second = _number_at(words, other) if joined else None
        if second and second[0] * second[1] > digits:
            upper, end = second[0] * second[1], second[2]
            if times == 1 and digits * second[1] < upper:  # "10 to 20 lakh"
                times = second[1]
            if begin and words[begin - 1] in ("between", "from"):
                begin -= 1
        number = digits * times
        after = end
        for more, ways in (("max", OR_LESS), ("min", OR_MORE)):
            for skipped in (0, 1):  # "4 stars or more"
                more_size = 0 if limit or upper else message.starts_with(end + skipped, phrases(ways))
                if more_size and not (skipped == 0 and words[end] in UNITS):  # "90 min" are minutes
                    limit, after = more, end + skipped + more_size

        column, factor = _column_for(number, message, begin, start, end, claimed, bool(limit) or upper is not None, dated, table)
        shown = " ".join(words[start:end + (1 if words[end:end + 1] and words[end] in UNITS else 0)])
        if not column:
            if words[end:end + 1] and words[end] in UNITS:
                reading.notes.append(f"Nothing in this data says anything about “{shown}”.")
                message.take(start, end - start)
            elif limit:
                example = next((c for c in table.ranges if c not in table.years), None)
                hint = f" Name the number too, as in “{snake(example).replace('_', ' ')} {' '.join(words[begin:end])}”." if example else ""
                reading.notes.append(f"I can't tell what “{shown}” is about.{hint}")
                message.take(start, end - start)
            i = end
            continue
        number, upper = _tidy(number * factor), None if upper is None else _tidy(upper * factor)
        flipped = begin and words[begin - 1] in ("not", "no")
        if upper is not None:
            wish = {"min": number, "max": upper}
        elif limit == "before":
            wish = {"min": number} if flipped else {"max": number - (column in table.years)}
        elif limit == "after":
            wish = {"max": number} if flipped else {"min": number + (column in table.years)}
        elif limit == "about":
            wish = number
        elif limit:
            wish = {limit: number}
            strictly = words[start - 1] in STRICTLY and not {"no", "not"}.intersection(words[begin:start])
            if strictly and number in table.steps.get(column, []) and "cost" not in table.measured[column]:
                beyond = [step for step in table.steps[column] if (step > number if limit == "min" else step < number)]
                if beyond:  # "more than 5 seats" are 6 or more
                    wish = {limit: min(beyond) if limit == "min" else max(beyond)}
        else:
            wish = _plain_number(number, column, words[begin - 1] if begin else "", "".join(words[end:end + 1]), table)
        reading.wanted[column] = wish
        after = max(after, end + (words[end:end + 1] != [] and words[end] in UNITS))
        message.take(begin, after - begin)
        claimed.update(at for at in (begin - 1, after) if 0 <= at < len(words) and stem(words[at]) in map(stem, _name_words(column)))
        i = end


def _tidy(number: float) -> float:
    return round(number, 4)


def _plain_number(number: float, column: str, before: str, after: str, table: Table) -> Any:
    """What a number asks for when nothing says whether it is a limit: "500 pallets", "3 days", "7 seats" or "150 cc"."""
    concept, exact = concept_of(column), number in table.steps.get(column, [])
    if concept and column not in table.years and not (exact and after in ("star", "stars")):  # "3 star hotels" are not 5 star ones
        return {"max" if concept.better == "low" else "min": number}
    if column in table.years or exact:
        return {"min": number, "max": number}
    return {"max": number} if before in ("in", "within") else number


# --- Preferences ---------------------------------------------------------------------------


@lru_cache(maxsize=None)
def _ways_to_prefer() -> Dict[str, List[Tuple[List[str], List[Tuple[str, str]]]]]:
    """By first word: the phrases that say what is preferred, longest first, with what each can mean."""
    meanings: Dict[Tuple[str, ...], List[Tuple[str, str]]] = {}
    for measure, end, ways in PREFERENCES:
        for phrase in phrases(ways):
            meanings.setdefault(tuple(phrase), []).append((measure, end))
    found: Dict[str, List[Tuple[List[str], List[Tuple[str, str]]]]] = {}
    for phrase in sorted(meanings, key=len, reverse=True):
        found.setdefault(phrase[0], []).append((list(phrase), meanings[phrase]))
    return found


def _read_order(message: Message, table: Table) -> Dict[str, str]:
    """The numbers with the end that comes first said after them: "price low to high", or "by rating, highest first"."""
    words, order = message.words, {}
    for i, word in enumerate(words):
        if word == "order" and "by" in words[i + 1:i + 3]:  # "order them by price" is not about an order
            message.take(i)
    for end, ways in ORDERS.items():
        for phrase in sorted(phrases(ways), key=len, reverse=True):
            for at in list(message.find(phrase)):
                begin, column = at, None
                for i in range(at - 1, max(at - 7, -1), -1):  # back over the name
                    longer = None if message.used[i] else _numeric_column(words[i:at], table)
                    if longer and stem(words[i]) in _said_for(longer, table):
                        begin, column = i, longer
                    elif words[i] not in ("per", "of", "from", "in"):
                        break
                if column:
                    order[column] = end
                    message.take(begin, at + len(phrase) - begin)
    return order


def _read_preferences(message: Message, table: Table, reading: Reading):
    words, prefer, missing, said = message.words, _read_order(message, table), [], set()
    opposite = {"low": "high", "high": "low"}

    def better(column: str) -> str:
        concept = concept_of(column)
        return concept.better if concept else "high"

    def choose(column: str, end: str):
        said.add(i)
        if column not in prefer or words[i - 1:i] != ["to"]:  # "newest to oldest" starts with the newest
            prefer[column] = opposite[end] if message.is_negated(i) else end

    for i in range(len(words)):
        if message.used[i]:
            continue
        ways = [(phrase, meanings) for phrase, meanings in _ways_to_prefer().get(words[i], []) if i in message.find(phrase)]
        if words[i] in MORE_OF | LESS_OF | BETTER and not any(len(phrase) > 1 for phrase, _ in ways):
            # "big budget", "lowest cost per shipment", "by rating"
            broad = words[i].endswith("st") or words[i] in ("maximum", "minimum", "by")
            window = [w for w, _ in takewhile(lambda x: not x[1], zip(words[i + 1:i + (5 if broad else 3)], message.used[i + 1:]))]
            column = _numeric_column(window, table)
            named = {stem(p) for p in snake(column).split("_")} if column else set()
            if column and (broad or {stem(w) for w in window} & named):
                choose(column, "high" if words[i] in MORE_OF else "low" if words[i] in LESS_OF else better(column))
                message.take(i, 1 + sum(1 for _ in takewhile(lambda w: stem(w) in named, window)))
                continue
            if words[i].endswith("est") and words[i] not in BETTER and not ways:
                message.take(i)
                if window and window[0] not in KNOWN_WORDS | THINGS and not _as_written(window[0], table):
                    missing.append(f"{words[i]} {window[0]}")  # "highest torque" where nothing measures it
                    message.take(i + 1)
                continue
        if ways and not any(m in table.measured[c] for _, meanings in ways for m, _ in meanings for c in table.kinds):
            missing += [" ".join(phrase) for phrase, _ in ways[:1] if not FILLER.issuperset(phrase)]
            message.take(i, len(ways[0][0]))
        for phrase, meanings in ways:
            hit = next(((m, end) for m, end in meanings if any(m in table.measured[c] for c in table.kinds)), None)
            if not hit:
                continue
            measure, end = hit
            columns = table.years if measure == "year" else [c for c in table.kinds if measure in table.measured[c]]
            numeric = [c for c in columns if table.kinds[c] == "number"]
            levels = next((c for c in columns if {"low", "high"} <= {v.lower() for v in table.values.get(c, [])}), None)
            if numeric:
                nearby = {stem(w) for w in words[i:i + 5]}
                choose(max(numeric, key=lambda c: len({stem(p) for p in snake(c).split("_")} & nearby)), end)
            elif levels:
                end = opposite[end] if message.is_negated(i) else end
                reading.wanted[levels] = next(v for v in table.values[levels] if v.lower() == end)
            message.take(i, len(phrase))
            break
    said.update(i for i, word in enumerate(words) if word in ("best", "top"))
    for i in list(message.find(["first"])):  # "newest first" and "the best ones first", but not "a new first contact movie"
        if said.intersection(range(max(message.clause(i)[0], i - 4), i)) and (i + 1 in message.starts or message.used[i + 1] or words[i + 1] in FILLER):
            message.take(i)
    reading.notes += [f"Nothing in this data says what is “{way}”, so that did not count." for way in dict.fromkeys(missing)]
    if prefer:
        reading.prefer = prefer


def _said_for(column: str, table: Table) -> Set[str]:
    """The words that name a column or what it measures."""
    measured = (word for measure in table.measured.get(column, ()) for word in CONCEPT_WORDS.get(measure, "").split())
    return {stem(word) for word in (*_name_words(column), *measured)}


def _forget(message: Message, table: Table, reading: Reading):
    """Drops what no longer matters: "any mode is fine", "forget the price"."""
    for i, word in enumerate(message.words):
        if word not in UNDO:
            continue
        after = [stem(w) for w in message.words[i + 1:i + 4] if w not in PASSED_OVER][:1]
        for column in {*reading.wanted, *reading.prefer}:
            if after and after[0] in _said_for(column, table):
                reading.wanted.pop(column, None)
                reading.prefer = {c: end for c, end in reading.prefer.items() if c != column}


# --- The rest ------------------------------------------------------------------------------

_GLUE = set("a an the some any my his her its their our your this that these those who which what how it they he she is are was were be been "
            "has have had do does to of as and or not no more most very really all me i you we".split())
_ENDS_TOPIC = {"in", "with", "from", "under", "over", "but", "by", "for", "before", "after", "since", "below", "above", "that", "between"}


def _as_written(word: str, table: Table) -> Optional[str]:
    """A word in the form names and descriptions have it: "write" for "writing"."""
    if stem(word) in table.texts:
        return word
    root = re.sub(r"(.)\1$", r"\1", re.sub(r"(ing|ed|e)$", "", word))
    forms = [root, root + "e", root + "ing", root + "ed", root + root[-1:] + "ing"] if len(root) > 2 else []
    return max((f for f in forms if stem(f) in table.texts), key=lambda f: table.texts[stem(f)], default=None)


def _find_topics(message: Message, table: Table) -> Tuple[List[str], List[str]]:
    """
    The words nothing else explains which the names or descriptions have, such as "haunted" and "house", and the
    ones to do without: "not about star wars or zombies" -> ["star wars", "zombies"].
    """
    if not table.texts:
        return [], []
    found, refused, topic, quiet = {}, {}, False, table.quiet | table.column_words
    for i, (word, used) in enumerate(zip(message.words, message.used)):
        if word in ("about", "regarding", "involving"):
            topic = True
        elif word in _ENDS_TOPIC | NEGATIONS:
            topic = False
        elif not used and len(word) > 2 and word not in _GLUE and (written := _as_written(word, table)):
            before_a_thing = word in SAYS_MORE_BEFORE_A_THING and THINGS.intersection(message.words[i + 1:i + 2])
            if not (topic or before_a_thing or word not in quiet):
                continue
            if i - 1 in refused and i not in message.starts:  # "star wars" is one thing
                refused[i] = f"{refused.pop(i - 1)} {written}"
                message.refused.add(i + 1)
            elif message.refuses(i, i + 1):
                refused[i] = written
            else:
                found[word] = written
    if not found and not refused:  # "laptops under 50000" says a lot in a shop that sells everything
        kinds = THINGS - table.nouns
        found = {word: word for word, used in zip(message.words, message.used) if not used and word in kinds and stem(word) in table.common}
    for i, word in enumerate(message.words):
        message.used[i] |= word in found or i in refused
    return list({stem(written): written for written in found.values()}.values()), list(refused.values())


def read(conversation: List[str], table: Table) -> Reading:
    """What a conversation asks of a table. Later messages overrule earlier ones."""
    reading, places = Reading(), {}
    # Without columns for places, "Paris" may still be in a name or a description.
    has_places = not table.texts or any(_geography(column) for column in table.values)
    for text in conversation:
        reading.notes = []  # what was said about earlier messages is known by now
        message = Message(_read_pairs(text, table, reading))
        adds = message.has(ADDS)
        _read_person(message, table, reading)
        _read_name(message, table, reading)
        _read_flags(message, table, reading)
        hits = _find_values(message, table)
        found = _find_places(message, table, reading.notes) if has_places else {}
        if None in found:
            places = {}  # "what about Germany" replaces a route
        places.update(found)
        if _fix_typos(message, table, reading.notes):
            _read_flags(message, table, reading)
            hits += _find_values(message, table)
        _apply_values(hits, message, table, reading, adds)
        _read_free(message, table, reading)
        for count in find_counts(" ".join(message.words)):
            if not message.used[count.at] and not _numeric_column(message.words[count.at + 1:count.at + 2], table):  # "5 star hotels"
                reading.count = count.number
                first = message.words[count.at - 1:count.at] == ["first"]  # "the first 5"
                message.take(count.at - first, 1 + first)
        if table.texts and message.used[1:2] == [True] and not message.used[0] and 0 < _small_number(message.words[0]) <= 50:
            reading.count = _small_number(message.words[0])  # "5 comedies"
            message.take(0)
        _read_decades(message, table, reading)
        _read_numbers(message, table, reading)
        words = set(message.words)
        reading.asks_average = bool(words & {"average", "avg", "mean"})
        if reading.asks_average:
            said = message.words if table.texts else [w for w in message.words if w not in ("average", "avg", "mean")]
            reading.average_of = _numeric_column(said, table)
        reading.asks_count = asks_how_many(message.words, table)
        reading.values_of = None if reading.asks_count else _column_to_list(message, table, bool(hits))
        for i, word in enumerate(message.words):
            if reading.values_of and stem(word) in {stem(w) for w in _name_words(reading.values_of)}:
                message.take(i)
        _read_preferences(message, table, reading)
        reading.worst = bool(words & {"worst", "bottom", "poorest"}) and not message.has("best to worst")
        _forget(message, table, reading)
        topics, refused = _find_topics(message, table)
        if topics:
            reading.about = list(dict.fromkeys([*(reading.about if adds else []), *topics]))
        reading.about = [word for word in reading.about if word not in refused]
        reading.without = list(dict.fromkeys(word for word in [*reading.without, *refused] if word not in topics))
        left = (word for word, used in zip(message.words, message.used) if not used and (word[0].isalpha() or (table.texts and word[0].isdigit())))
        reading.unknown = [word for word in dict.fromkeys(left) if word not in table.expected]
    explicit = dict(reading.wanted)
    _apply_places(places, table, reading)
    reading.wanted = {**reading.wanted, **explicit}
    reading.notes = list(dict.fromkeys(reading.notes))
    return reading


def how_well(reading: Reading) -> int:
    """How much of a message a table can make sense of, to guess which table it is about."""
    return 2 * sum(not is_blank(v) for v in reading.wanted.values()) + 3 * bool(reading.like or reading.without) + len(reading.prefer)
