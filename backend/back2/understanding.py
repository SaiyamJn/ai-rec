"""
Reads requests written in plain words, such as
"best carrier and a cold warehouse from Bangalore to Delhi by air, under 3 days".

`find_domains` says what a conversation is about. `read` turns it into requirements and preferences for one
table, by matching the words with that table's columns and values, so it works for uploaded data too.
"""
import re
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Set, Tuple

from columns import CONCEPTS, concept_of, is_blank, snake
from places import AREAS, CITY_COUNTRY, COUNTRY_NAMES, OTHER_NAMES

DOMAIN_WORDS = {
    "logistics_carriers": "carrier, carriers, transporter, transporters, courier, couriers, airline, airlines, trucker, truckers, "
                          "forwarder, forwarders, haulier, hauliers, 3pl, 3pls, trucking company, trucking companies, freight company, "
                          "freight companies, logistics company, logistics companies, shipping company, shipping companies, "
                          "shipping line, shipping lines, transport company, transport companies, logistics partner, logistics provider",
    "logistics_lanes": "lane, lanes, route, routes, trade lane, corridor, corridors",
    "logistics_warehouses": "warehouse, warehouses, warehousing, distribution center, distribution centre, distribution centers, "
                            "fulfillment center, fulfilment centre, fulfillment centers, storage, storage facility, storage space, "
                            "depot, depots, godown, godowns",
    "supply_chain_suppliers": "supplier, suppliers, vendor, vendors, manufacturer, manufacturers",
    "supply_chain_materials": "material, materials, raw material, raw materials",
    "supply_chain_skus": "sku, skus, product, products, item, items",
}
# These also name what is being shipped, bought or stored: "a warehouse for my products".
OBJECT_WORDS = {"product", "products", "item", "items", "material", "materials", "raw"}
# Other words for values and yes/no columns that tables of this kind often have.
SAME_VALUE = [
    ("air", "plane, planes, flight, flights, fly, flying, airfreight, aircraft, aeroplane, airplane, airline, airlines"),
    ("sea, ocean", "sea, ocean, by ship, vessel, vessels, boat, maritime, sea freight, ocean freight"),
    ("road", "truck, trucks, trucking, trucker, truckers, lorry, lorries, by van, highway"),
    ("rail", "train, trains, railway, railways"),
    ("multimodal", "intermodal, combined transport"),
    ("chilled", "cold, cool, cooled, refrigerated, fridge, cold storage, cold chain, perishable, perishables"),
    ("frozen", "cold, freezer, deep freeze, cold storage, cold chain"),
    ("full-auto", "automated, automation, automatic, fully automated, robotic"),
    ("metals", "metal, steel, aluminium, aluminum"),
    ("aluminum", "aluminium"),
    ("premium", "top grade, highest grade"),
]
SAME_FLAG = [  # word in the column name, what people say
    ("hazardous, hazmat", "hazardous, hazmat, dangerous goods, flammable"),
    ("temperature", "temperature controlled, refrigerated, reefer, cold, chilled, frozen, cold chain, perishable, perishables"),
    ("tracking", "tracking, tracked, trackable, track, gps"),
]
PREFERENCES = [  # concept, which end is asked for, how people say it
    ("cost", "low", "cheap, cheapest, cheaper, affordable, economical, inexpensive, low cost, lowest cost, low price, lowest price, "
                    "low priced, least expensive, less expensive, budget, cost effective, save money, best value, good value, value for money"),
    ("cost", "high", "expensive, most expensive, highest cost, highest price"),
    ("speed", "low", "fast, fastest, faster, quick, quickest, quicker, quickly, urgent, urgently, asap, rapid, soonest, speedy, "
                     "shortest transit, shortest time, shortest lead time, short lead time, least time, in a hurry"),
    ("speed", "high", "slow, slowest"),
    ("reliability", "high", "reliable, reliability, dependable, trusted, trustworthy, on time, punctual, consistent, "
                            "no delay, no delays, not delay, without delay, without delays, not late, never late"),
    ("rating", "high", "best rated, highest rated, top rated, well rated, high rated, popular, best reviewed, good reviews"),
    ("rating", "low", "worst rated, lowest rated"),
    ("quality", "high", "high quality, best quality, highest quality, top quality, good quality"),
    ("capacity", "high", "big, bigger, biggest, large, larger, largest, spacious, huge, high capacity, highest capacity, most space"),
    ("capacity", "low", "small, smaller, smallest, tiny"),
    ("distance", "low", "nearest, closest, shortest, shorter"),
    ("risk", "low", "safe, safest, safer, low risk, lowest risk"),
    ("shelf life", "high", "long lasting, longest lasting, long shelf life, longest shelf life"),
    ("order size", "low", "small orders, small order, low moq, lowest moq, small quantities"),
]
CONCEPT_WORDS = {
    "cost": "cost costs price prices rate rates charge charges fee spend usd dollar dollars eur euro euros inr rupees rs $ € £ ₹",
    "speed": "transit time delivery lead turnaround",
    "reliability": "reliability reliable on punctuality",
    "rating": "rating ratings rated stars star",
    "quality": "quality score",
    "capacity": "capacity space size",
    "distance": "distance length",
    "coverage": "radius reach coverage",
    "shelf life": "shelf life",
    "order size": "order moq minimum",
}
UNITS = {  # unit people write: word in the column name
    "day": "days", "days": "days", "km": "km", "kms": "km", "kilometers": "km", "kilometres": "km", "kg": "kg", "kgs": "kg", "kilos": "kg",
    "pallet": "pallets", "pallets": "pallets", "sqft": "sqft", "feet": "sqft", "cbm": "cbm", "cubic": "cbm", "teu": "teu", "teus": "teu",
    "containers": "teu", "ton": "tons", "tons": "tons", "tonnes": "tons", "%": "pct", "percent": "pct", "pct": "pct", "units": "qty", "pieces": "qty", "pcs": "qty",
}
AT_MOST = "under, below, within, less than, fewer than, at most, up to, upto, max, maximum, no more than, not more than, cheaper than, " \
          "lower than, shorter than, faster than, smaller than, not exceeding, <, <="
AT_LEAST = "over, above, more than, at least, atleast, min, minimum, greater than, higher than, larger than, bigger than, longer than, " \
           "no less than, not less than, better than, >, >="
ABOUT = "around, about, approximately, approx, roughly, close to, near"
LIKE = "like, similar to, similar, alternative to, alternatives to, alternative for, alternatives for, instead of, replacement for, " \
       "replace, comparable to, same as"
OR_LESS = "or less, or fewer, or under, or below, max, maximum, at most"
OR_MORE = "or more, or above, or over, or higher, and above, plus, min, minimum, at least"

NUMBER_WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
NEGATIONS = {"no", "not", "without", "non", "except", "excluding", "avoid", "avoiding"}
REFERS_BACK = "there, same, also, too, instead, those, these, that route, this route, what about, how about, for it, and a, and the, now"
WEAK_VALUES = {"low", "medium", "high", "y", "n", "yes", "no", "true", "false", "other"}  # only next to a word from the column's name
REGION_WORDS = {"northern": "north", "southern": "south", "eastern": "east", "western": "west"}
FILLER = set(
    "a an the of for to from in on at by via with and or i we me my our us you it is are be do can could would should will want wants "
    "need needs needed find show give get getting go going send sending ship shipping move moving transport transporting goods cargo freight "
    "please some any best better good great top worst recommend recommended recommendation suggest list which what who where how when "
    "that this there these those than then per between into out within under over above below about around near more most less least "
    "supply chain logistics delivery deliver delivering company companies service services option options way ways using through "
    "have has only also just like looking help choose pick ideal suitable right new old city country region place places shipment shipments "
    "store storing storage business industry market total order orders time times days small large price prices cost costs grade class "
    "pallets pallet units pieces capacity quality rating rated reliable express standard "
    "hey hi hello thanks thank pls plz kindly sir madam ok okay sure actually really very much many lot lots bit maybe perhaps am was were been "
    "did does ca wo may might must if because since while as tell give provide know see check detail details info information something "
    "anything someone thing things client clients customer customers team boss today tomorrow soon later currently nearby value change changes "
    "likes print refer scope stats safely produces thats whats its lets average avg mean number take takes taking took".split()
)


KNOWN_WORDS = FILLER | set(UNITS) | {
    word
    for listed in [*DOMAIN_WORDS.values(), *(o for _, o in SAME_VALUE), *(o for _, o in SAME_FLAG), *(o for *_, o in PREFERENCES),
                   *CONCEPT_WORDS.values(), AT_MOST, AT_LEAST, ABOUT, REFERS_BACK]
    for word in re.findall(r"\w+", listed)
}


def phrases(text: str) -> List[List[str]]:
    return [tokens(p) for p in text.split(", ")]


def tokens(text: Any) -> List[str]:
    """Lower-case words, numbers and symbols: "C-TPAT, 1,500kg" -> ["c", "tpat", "1500", "kg"]."""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", str(text).lower())
    text = re.sub(r"['’](s|d|m|ll|re|ve)\b", "", re.sub(r"n['’]t\b", " not", text))
    text = re.sub(r"(\d)(k|kg|kgs|km|kms|days?|sqft|cbm|teus?|pallets)\b", r"\1 \2", text)
    return re.findall(r"\d+(?:\.\d+)?(?![a-z])|[^\W_]+|[%$€£₹]|[<>]=?", text)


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
    close = [(typos_between(word, n), n) for n in names if n[0] == word[0] and abs(len(n) - len(word)) <= allowed]
    best = min(close, default=(9, None))
    return best[1] if best[0] <= allowed else None


class Message:
    """The words of one message, and which of them are already understood."""

    def __init__(self, text: str):
        self.words = tokens(text)
        self.used = [False] * len(self.words)
        # Short codes such as "IN" or "US" are only codes when typed in capitals.
        self.codes = set() if text.isupper() else {w.lower() for w in re.findall(r"\b[A-Z]{2}\b", text)}
        self.names = set() if text.isupper() else {w.lower() for w in re.findall(r"\b[A-Z][a-z]+", text)}

    def find(self, phrase: List[str]) -> Iterable[int]:
        """Where a phrase starts, ignoring words that are taken. "pick and pack" also counts as "pick pack"."""
        for i in range(len(self.words)):
            if self._matches(i, phrase):
                yield i

    def _matches(self, start: int, phrase: List[str]) -> bool:
        at = start
        for k, word in enumerate(phrase):
            if k and at < len(self.words) and self.words[at] == "and" and word != "and":
                at += 1
            if at >= len(self.words) or self.used[at] or self.words[at] != word:
                return False
            at += 1
        return True

    def take(self, start: int, count: int = 1):
        for i in range(start, min(start + count, len(self.used))):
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
        return bool(NEGATIONS & set(self.words[max(0, start - 2):start]))


@dataclass
class Table:
    """What a request can be matched with: the kind of each column and the values of the non-numeric ones."""

    kinds: Dict[str, str]
    values: Dict[str, List[str]]
    ranges: Dict[str, Tuple[float, float]]
    names: Dict[str, str] = field(default_factory=dict)  # what can be recommended, by its words: "wh del 004" -> "WH-DEL-004"

    @cached_property
    def vocabulary(self) -> Set[str]:
        """Every word that means something here, besides places."""
        columns = (word for column in self.kinds for word in _name_words(column))
        values = (word for column, options in self.values.items() if not _geography(column) for v in options for word in tokens(v))
        return KNOWN_WORDS.union(columns, values)


@dataclass
class Reading:
    """What a conversation asks of one table."""

    wanted: Dict[str, Any] = field(default_factory=dict)
    prefer: Dict[str, str] = field(default_factory=dict)
    like: Optional[str] = None  # the name of an item to find similar ones for
    worst: bool = False
    asks_average: bool = False
    average_of: Optional[str] = None  # the column whose average is asked for
    asks_count: bool = False  # "how many warehouses ..."
    notes: List[str] = field(default_factory=list)
    unknown: List[str] = field(default_factory=list)  # words of the last message that mean nothing here

    @property
    def request(self) -> Tuple:
        """Everything that changes the answer."""
        return self.wanted, self.prefer, self.like, self.worst, self.asks_average, self.average_of, self.asks_count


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
    message = Message(text)
    return any(True for p in phrases(REFERS_BACK) for _ in message.find(p))


class Count(NamedTuple):
    number: int
    at: int  # which word says so
    domain: Optional[str]  # None: not for one domain in particular


def find_counts(text: str) -> List[Count]:
    """How many results a message asks for, as in "top 5" or "3 carriers and 2 warehouses"."""
    words, found = tokens(text), []
    things = {w: domain for domain, names in DOMAIN_WORDS.items() for w in names.split(", ")}
    things.update({"options": None, "results": None, "choices": None})
    for i, word in enumerate(words):
        number = int(word) if word.isdigit() else NUMBER_WORDS.get(word, 0)
        after = words[i + 1:i + 4]
        limit = i > 0 and words[i - 1] in ("under", "over", "within", "than", "least")
        if not 1 <= number <= 50 or limit or (after and after[0] in UNITS):
            continue
        ranked = i > 0 and words[i - 1] in ("top", "best", "worst", "cheapest", "fastest", "bottom", "first")
        thing = next((w for w in after if w in things), None)
        if ranked or (thing and (word.isdigit() or number > 1)):
            found.append(Count(number, i, things.get(thing)))
    return found


def asks_how_many(words: List[str]) -> bool:
    """Whether words ask for a number of things: "how many warehouses are in Delhi", but not "how many days"."""
    things = {w for names in DOMAIN_WORDS.values() for w in names.split(", ")}
    return any(
        words[i:i + 2] in (["how", "many"], ["number", "of"])
        and words[i + 2:i + 3] and words[i + 2] not in UNITS and things & set(words[i + 2:i + 6])
        for i in range(len(words))
    )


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
    """The places a message names, by role: "from", "to" or None for a plain "in Delhi"."""
    names: Dict[str, Place] = {" ".join(tokens(c)): ("city", c) for c in CITY_COUNTRY}
    names.update({" ".join(tokens(o)): ("city", c) for o, c in OTHER_NAMES.items()})
    names.update({n: ("country", code) for code, listed in COUNTRY_NAMES.items() for n in listed if n not in names})
    names.update({n: ("area", n) for n in AREAS})
    for column, options in table.values.items():
        kind = (_geography(column) or (None,))[0]
        if kind == "city":
            names.update({" ".join(tokens(v)): ("city", v) for v in options})
        elif kind == "region":
            names.update({" ".join(tokens(v)): ("region", v) for v in options})
            names.update({w: ("region", r) for w, r in REGION_WORDS.items() if r in map(str.lower, options)})
    single = [n for n in names if " " not in n and len(n) >= 5]

    found: List[Tuple[int, int, Place]] = []  # start, end, place
    i, words = 0, message.words
    while i < len(words):
        size, place = 0, None
        for n in (3, 2, 1):
            if " ".join(words[i:i + n]) in names and not any(message.used[i:i + n]):
                size, place = min(n, len(words) - i), names[" ".join(words[i:i + n])]
                break
        if not place and words[i] in message.codes and words[i].upper() in COUNTRY_NAMES:
            size, place = 1, ("country", words[i].upper())
        if not place and len(words[i]) >= 4 and words[i].isalpha() and not message.used[i] and words[i] not in table.vocabulary:
            before, after = words[i - 1] if i else "", words[i + 1:i + 2]
            follows = bool(found) and found[-1][1] in (i, i - 1)  # right after a place, or "Delhi and ..."
            if before in FROM_WORDS | TO_WORDS | {"in", "near", "at", "around"} or after == ["to"] or follows:
                meant = misspelled(words[i], single) if len(words[i]) >= 5 else None
                if meant:
                    size, place = 1, names[meant]
                    notes.append(f"Read “{words[i]}” as {place[1] if place[0] == 'city' else meant.title()}.")
                elif before == "from" or words[i] in message.names and before in ("to", "in", "near", "at"):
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
        if before and before[-1] in FROM_WORDS:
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
        named = " and ".join(dict.fromkeys(_place_name(*p) for p in [*ends, *plain]))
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


def _place_name(kind: str, name: str) -> str:
    return name if kind == "city" else (COUNTRY_NAMES[name][0] if kind == "country" else name).title()


def _match_places(places: List[Place], columns: Dict[str, str], table: Table, reading: Reading):
    """Turns places into requirements on the most precise column that knows them, and notes which ones do not count."""

    def value_of(kind: str, *names: str) -> List[str]:
        options = {v.lower(): v for v in table.values.get(columns.get(kind), [])}
        return [options[n.lower()] for n in names if n.lower() in options][:1]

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
            values = [] if cities else [v for code in codes if code for v in value_of("country", code, *COUNTRY_NAMES[code])]
            if kind == "city" and values:
                missing = f"{shown} is not in this data" if columns.get("city") else "This data does not name cities"
                reading.notes.append(f"{missing}, so all of {_place_name('country', codes[0])} counts.")
        if not values:
            reading.notes.append(f"{shown} is not in this data, so it did not count.")
        matched.setdefault(column, []).extend(v for v in values if v not in matched.get(column, []))
    for kind, values in matched.items():
        if values:
            reading.wanted[columns[kind]] = values if len(values) > 1 else values[0]


# --- Values, numbers and preferences -------------------------------------------------------


def _name_words(column: str) -> List[str]:
    skip = {"is", "has", "available", "capable", "required", "controlled", "type", "level", "typical", "base", "id", "ids", "per"}
    return [w for w in snake(column).split("_") if w not in skip]


def _fix_typos(message: Message, table: Table, notes: List[str]):
    """Reads "hazrdous" as hazardous. Only one letter may be off, or ordinary words would turn into others."""
    for i, word in enumerate(message.words):
        if message.used[i] or len(word) < 5 or not word.isalpha() or word in table.vocabulary:
            continue
        meant = misspelled(word, (known for known in table.vocabulary if len(known) >= 5), allowed=1)
        if meant:
            message.words[i] = meant
            if meant not in FILLER and meant.rstrip("s") != word.rstrip("s"):
                notes.append(f"Read “{word}” as {meant}.")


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


def _read_values(message: Message, table: Table, reading: Reading):
    for column, options in table.values.items():
        if _geography(column):
            continue
        name = _name_words(column)
        if _is_flag(options):
            said = [[w] for w in name if len(w) > 3] + [name]
            said += [p for words, others in SAME_FLAG if set(words.split(", ")) & set(name) for p in phrases(others)]
            for phrase in sorted(said, key=len, reverse=True):
                start = next(iter(message.find(phrase)), None)
                if start is not None:
                    wants_no = message.is_negated(start)
                    reading.wanted[column] = next(v for v in options if (v.lower() in ("n", "no", "false")) == wants_no or len(options) == 1)
                    break
            continue

        said_values: Dict[str, List[List[str]]] = {}
        for value in options[:500]:
            said_values[value] = [tokens(value)]
            for names, others in SAME_VALUE:
                if value.lower() in names.split(", "):
                    said_values[value] += phrases(others)
        chosen, refused, taken = [], [], []
        for value, ways in sorted(said_values.items(), key=lambda item: -len(tokens(item[0]))):
            for phrase in ways:
                for start in message.find(phrase) if phrase else ():
                    weak = len(phrase) == 1 and (len(phrase[0]) < 3 or phrase[0] in WEAK_VALUES or phrase[0].isdigit())
                    beside = message.words[max(0, start - 1):start] + message.words[start + 1:start + 2]
                    if weak and not set(beside) & set(name):
                        continue
                    (refused if message.is_negated(start) else chosen).append(value)
                    taken.append((start, len(phrase)))
                    break
                if value in chosen or value in refused:
                    break
        for start, size in taken:
            message.take(start, size)
        if chosen:
            reading.wanted[column] = chosen if len(chosen) > 1 else chosen[0]
        elif refused:
            reading.wanted[column] = [v for v in options if v not in refused]


def _numeric_column(words: List[str], table: Table, unit: Optional[str] = None, number: Optional[float] = None) -> Optional[str]:
    """The numeric column that a few words from a message are about, if any."""
    best, best_score = None, 0.0
    for column, kind in table.kinds.items():
        if kind != "number":
            continue
        parts, concept = snake(column).split("_"), concept_of(column)
        if unit and (unit not in parts or f"per_{unit}" in snake(column)):
            continue
        about = CONCEPT_WORDS.get(concept.name, "").split() if concept else []
        score = sum(1.0 for w in set(words) if w in parts) + (1.5 if set(words) & set(about) else 0)
        if unit:
            score += 1 + (0.5 if concept and concept.name == "speed" else 0)
        if score and number is not None:
            low, high = table.ranges[column]
            score += 0.6 if low <= number <= high else 0
        if score > best_score:
            best, best_score = column, score
    return best


def _read_numbers(message: Message, table: Table, reading: Reading):
    words = message.words
    comparisons = [("max", phrases(AT_MOST)), ("min", phrases(AT_LEAST)), ("about", phrases(ABOUT))]
    i = 0
    while i < len(words):
        if message.used[i] or not re.fullmatch(r"\d+(\.\d+)?", words[i]):
            i += 1
            continue
        number, after = float(words[i]), i + 1
        if words[after:after + 1] == ["k"]:
            number, after = number * 1000, after + 1
        start = i - 1 if i and words[i - 1] in "$€£₹" else i
        size, sense = max(((message.ends_with(start, options), sense) for sense, options in comparisons), key=lambda x: x[0])
        between = start >= 1 and words[start - 1] == "between" and words[after:after + 1] == ["and"] and re.fullmatch(r"\d+(\.\d+)?", " ".join(words[after + 1:after + 2]))
        upper = None
        if between:
            upper, after = float(words[after + 1]), after + 2
        tail = words[after:after + 4]
        for more_sense, options in (("max", phrases(OR_LESS)), ("min", phrases(OR_MORE))):
            if not size and any(message.starts_with(after + k, options) for k in (0, 1)):
                sense, size = more_sense, 1
        lead = [w for w in words[max(0, start - size - 3):start] if w not in ("to", "the", "and", "a", "of")]
        unit = next((UNITS[w] for w in tail[:1] if w in UNITS), None)
        symbols = [words[start]] if start < i else []
        column = _numeric_column([*lead, *tail, *symbols], table, unit, number)
        if not column:
            if unit or size:
                reading.notes.append(f"Nothing in this data says anything about “{' '.join(words[start:after + (1 if tail else 0)])}”.")
            i = after
            continue
        if between:
            reading.wanted[column] = {"min": number, "max": upper}
        elif size and sense == "about":
            reading.wanted[column] = number
        else:
            if not size:  # "500 pallets" means at least that, "3 days" at most
                concept = concept_of(column)
                sense = "max" if concept and concept.better == "low" else "min"
            reading.wanted[column] = {sense: number}
        message.take(max(0, start - size), after - max(0, start - size) + (1 if unit else 0))
        i = after


def _read_preferences(message: Message, table: Table, reading: Reading):
    concepts = {c.name: c for c in CONCEPTS}
    prefer: Dict[str, str] = {}
    for name, end, ways in PREFERENCES:
        starts = message.take_all(phrases(ways))
        if not starts:
            continue
        end = {"low": "high", "high": "low"}[end] if any(message.is_negated(s) for s in starts) else end
        nearby = [w for s in starts for w in message.words[s:s + 5]]
        columns = [c for c in table.kinds if (concept := concept_of(c)) and concept.name == name]
        numeric = [c for c in columns if table.kinds[c] == "number"]
        levels = next((c for c in columns if {"low", "high"} <= {v.lower() for v in table.values.get(c, [])}), None)
        if numeric:
            prefer[max(numeric, key=lambda c: len(set(snake(c).split("_")) & set(nearby)))] = end
        elif levels:
            reading.wanted[levels] = next(v for v in table.values[levels] if v.lower() == end)
        elif concepts[name].is_quality:
            reading.notes.append(f"This data does not say anything about {name}, so that did not count.")
    superlatives = {"highest": "high", "most": "high", "greatest": "high", "longest": "high", "maximum": "high",
                    "lowest": "low", "least": "low", "fewest": "low", "minimum": "low"}
    for i, word in enumerate(message.words):
        if message.used[i] or not (word in superlatives or word == "by"):
            continue
        column = _numeric_column(message.words[i + 1:i + 5], table)
        if column:
            concept = concept_of(column)
            prefer[column] = superlatives.get(word) or (concept.better if concept else "high")
    if prefer:
        reading.prefer = prefer


def _read_name(message: Message, table: Table, reading: Reading):
    """An item to find similar ones for, as in "alternatives to WH-DEL-004"."""
    if not table.names or not any(True for p in phrases(LIKE) for _ in message.find(p)):
        return
    for size in range(min(len(message.words), 7), 0, -1):
        for i in range(len(message.words) - size + 1):
            name = table.names.get(" ".join(message.words[i:i + size]))
            if name:
                message.take(i, size)
                reading.like = name
                return


def read(conversation: List[str], table: Table) -> Reading:
    """What a conversation asks of a table. Later messages overrule earlier ones."""
    reading, places = Reading(), {}
    for text in conversation:
        reading.notes = []  # what was said about earlier messages is known by now
        message = Message(_read_pairs(text, table, reading))
        _read_name(message, table, reading)
        found = _find_places(message, table, reading.notes)
        if None in found:
            places = {}  # "what about Germany" replaces a route
        places.update(found)
        _fix_typos(message, table, reading.notes)
        _read_values(message, table, reading)
        for count in find_counts(" ".join(message.words)):
            message.take(count.at)
        _read_numbers(message, table, reading)
        words = set(message.words)
        reading.asks_average = bool(words & {"average", "avg", "mean"})
        if reading.asks_average:
            reading.average_of = _numeric_column([w for w in message.words if w not in ("average", "avg", "mean")], table)
        reading.asks_count = asks_how_many(message.words)
        _read_preferences(message, table, reading)
        reading.worst = bool(words & {"worst", "bottom", "poorest"})
        for i in message.find(["any"]):
            for column in [c for c in reading.wanted if message.words[i + 1:i + 2] and message.words[i + 1] in _name_words(c)]:
                del reading.wanted[column]
        left = (word for word, used in zip(message.words, message.used) if not used and word.isalpha())
        reading.unknown = [word for word in dict.fromkeys(left) if word not in table.vocabulary]
    explicit = dict(reading.wanted)
    _apply_places(places, table, reading)
    reading.wanted = {**reading.wanted, **explicit}
    reading.notes = list(dict.fromkeys(reading.notes))
    return reading


def how_well(reading: Reading) -> int:
    """How much of a message a table can make sense of, to guess which table it is about."""
    return 2 * sum(not is_blank(v) for v in reading.wanted.values()) + 3 * bool(reading.like) + len(reading.prefer)
