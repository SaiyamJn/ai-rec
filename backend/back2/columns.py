"""What the columns of any table hold and mean. Shared by the engine, the API and the Super agent."""
import re
from typing import List, NamedTuple, Optional, Tuple

import pandas as pd

BLANKS = {"", "nan", "none", "null"}
_SEPARATOR = re.compile(r"\s*[|;,]\s*")
_MAX_WORDS = 4  # longer pieces are sentences, not values
_DATE = r"^\s*(?:(\d{4})[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.](\d{4}))\b"
_NAMES_ROWS = re.compile(r"^unnamed|(^|_)(id|uuid|no|index|serial|phone|email|url|link)$")


class Concept(NamedTuple):
    name: str
    pattern: str  # matched against the column name in snake_case; the first concept that matches wins
    better: str  # "high" or "low"
    is_quality: bool = True  # False: a size or a place on a scale, only better when someone asks for it


CONCEPTS = [
    Concept("reliability", r"on_time|reliab|punctual|fill_rate|uptime", "high"),
    Concept("risk", r"risk", "low"),
    Concept("problems", r"defect|wast(e|age)|stockout|error|damage|complaint|delay|late(ness)?$", "low"),
    Concept("rating", r"rating|stars|review|vote_average", "high"),
    Concept("quality", r"quality|score|accuracy|popular|(^|_)votes?(_|$)", "high"),
    Concept("efficiency", r"efficien|kmpl|mpg", "high"),
    Concept("shelf life", r"shelf|warranty", "high"),
    Concept("cost", r"cost|price|fee$|fare|tariff", "low"),
    Concept("speed", r"transit|lead_time|delivery|turnaround", "low"),
    Concept("distance", r"distance", "low", is_quality=False),
    Concept("coverage", r"radius|coverage", "high", is_quality=False),
    Concept("order size", r"min_order|moq", "low", is_quality=False),
    Concept("capacity", r"capacity|volume|pallets|sqft|storage", "high", is_quality=False),
]


_UNITS = {
    "pct": "%", "percent": "%", "days": "days", "hours": "hours", "minutes": "minutes", "km": "km", "kg": "kg", "tons": "tons",
    "sqft": "sq ft", "cbm": "m³", "teu": "TEU", "pallets": "pallets", "kmpl": "km/l", "usd": "USD", "eur": "EUR", "gbp": "GBP", "inr": "INR",
}
_WORDS = {
    "avg": "average", "mean": "average", "min": "minimum", "max": "maximum", "qty": "quantity", "dest": "destination",
    "id": "ID", "ids": "IDs", "sku": "SKU", "skus": "SKUs", "abc": "ABC", "bom": "BOM", "typical": "",
}


def snake(name: str) -> str:
    """'On Time %' -> 'on_time'."""
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", str(name)).lower()).strip("_")


def concept_of(column: str) -> Optional[Concept]:
    name = snake(column)
    return next((c for c in CONCEPTS if re.search(c.pattern, name)), None)


def label_and_unit(column: str) -> Tuple[str, str]:
    """How to show a column: 'avg_transit_days' -> ('Average transit', 'days'), 'cost_per_kg' -> ('Cost per kg', '')."""
    if " " in column.strip():
        return column.strip(), ""  # someone already wrote it for people
    words = snake(column).split("_")
    at = next((i for i, w in enumerate(words) if i and w in _UNITS and words[i - 1] != "per"), None)
    unit = _UNITS[words.pop(at)] if at else ""
    text = " ".join(filter(None, (_WORDS.get(w, w) for w in words)))
    return text[:1].upper() + text[1:], unit


def is_blank(value) -> bool:
    return value is None or str(value).strip().lower() in BLANKS


def filled(series: pd.Series) -> pd.Series:
    """The column's values as trimmed text, without the blank ones."""
    text = series.dropna().astype(str).str.strip()
    return text[~text.str.lower().isin(BLANKS)]


def split_values(cell) -> List[str]:
    """'a|b, c' -> ['a', 'b', 'c']."""
    return [] if is_blank(cell) else [part for part in _SEPARATOR.split(str(cell).strip()) if part]


def to_numbers(series: pd.Series) -> pd.Series:
    """The column as numbers, NaN where that is not possible. Dates count by their year."""
    numbers = pd.to_numeric(series, errors="coerce")
    if numbers.notna().any() or pd.api.types.is_numeric_dtype(series):
        return numbers.astype(float)
    years = series.astype(str).str.extract(_DATE)
    return years[0].fillna(years[1]).astype(float)


def column_kind(series: pd.Series) -> str:
    """'number', 'choice' (one value per cell) or 'list' (several values per cell, such as "a|b")."""
    if pd.api.types.is_bool_dtype(series):
        return "choice"
    if pd.api.types.is_numeric_dtype(series):
        return "number"
    text = filled(series)
    if text.empty:
        return "choice"
    if to_numbers(text).notna().mean() >= 0.5:
        return "number"
    parts = text.map(split_values)
    if (parts.str.len() > 1).mean() < 0.05:
        return "choice"
    # A list repeats a limited set of short values; prose and addresses do not.
    values = parts.explode()
    words = pd.to_numeric(values, errors="coerce").isna().mean() > 0.5
    short = (values.str.split().str.len() <= _MAX_WORDS).mean() > 0.95
    return "list" if words and short and values.nunique() <= 0.5 * len(values) else "choice"


def is_comparable(series: pd.Series, kind: str) -> bool:
    """
    Whether rows can be compared by this column. Not if every row holds the same value, or if the column
    only names or numbers the rows: closeness of two database ids says nothing.
    """
    values = filled(series)
    distinct = values.nunique()
    one_each = len(values) >= 20 and distinct > 0.9 * len(values)
    return distinct > 1 and not (one_each and (kind == "choice" or _NAMES_ROWS.search(snake(series.name))))


def options(series: pd.Series, kind: str) -> List[str]:
    """The distinct values someone can ask for in a choice or list column."""
    text = filled(series)
    return sorted(set(text.map(split_values).explode()) if kind == "list" else set(text))
