"""
Parameter-driven recommender: ranks the values of one column of any table by what the caller asks for.

What can be asked for, per column:
    "air"                   the column holds this value
    ["Delhi", "Mumbai"]     any of these; a column that lists several values must hold all of them
    12.5                    as close to this number as possible
    {"min": 2, "max": 5}    inside this range (either end can be left out)

Rows that fit equally well are ranked by quality: what users rated them, and columns whose name says
which direction is better (cost, transit time, reliability...). The hybrid model is this recommender
trained on a table that also has ratings.
"""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, issparse
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from columns import column_kind, concept_of, is_blank, is_comparable, is_prose, options, split_values, to_numbers

# Columns the hybrid model adds to the table.
MEAN_RATING = "mean_rating"
RATING_COUNT = "rating_count"
EXPECTED_RATING = "expected_rating"

# How many ratings of its own an item needs before they outweigh what similar items get.
RATINGS_TO_TRUST = 3

# Weight of each part of the score that is not a hard requirement.
SIMILARITY_WEIGHT, PREFERENCE_WEIGHT, QUALITY_WEIGHT = 4.0, 2.5, 1.0

MAX_WORDS = 10_000  # bounds the vocabulary of descriptions
NEARBY = 0.25  # numbers this close, in standard deviations, count as "what was asked for"
ROWS_PER_TARGET = 3  # a target value that covers many rows is judged by its best ones
MAX_FACTS = 6

Fit = Tuple[np.ndarray, np.ndarray]  # per row: how well it meets a requirement (0 to 1), and whether it fully does


def _plain(value):
    """A value that can be sent as JSON, with numbers rounded for reading."""
    if isinstance(value, (bool, np.bool_)):
        return str(bool(value))
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return round(float(value), 2) if abs(value) >= 1 else float(f"{value:.3g}")
    return str(value).strip()


def _limits(value: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    """The ends of a {"min", "max"} range, where one that is left out is open. None when it is not such a range."""
    ends = {"min": -np.inf, "max": np.inf}
    try:
        ends.update({end: float(limit) for end, limit in value.items() if not is_blank(limit)})
    except (TypeError, ValueError):
        return None
    return (ends["min"], ends["max"]) if len(ends) == 2 else None


class ParameterDrivenRecommender:
    def __init__(self):
        self.df: Optional[pd.DataFrame] = None
        self.target_col: Optional[str] = None
        self.kinds: Dict[str, str] = {}  # feature column -> "number", "choice" or "list"
        self.comparable: List[str] = []  # the features worth asking for or comparing rows by
        self.prose: List[str] = []  # descriptions: they tell how alike two rows are, but nobody asks for one
        self.rating_range: Optional[List[float]] = None  # lowest and highest rating a user gave
        self.feature_matrix_ = None  # encoded rows, for the vector index
        self._cache: Dict[Any, Any] = {}

    @property
    def feature_cols(self) -> List[str]:
        return list(self.kinds)

    # --- Training ---

    def fit(self, df: pd.DataFrame, schema_map: dict):
        """
        `schema_map` needs 'target_column'; 'feature_cols' defaults to every other column. Give 'rating_range',
        the lowest and highest rating a user gave, when the table has the MEAN_RATING and RATING_COUNT columns.
        """
        self.target_col = schema_map.get("target_column")
        if not self.target_col or self.target_col not in df.columns:
            raise ValueError(
                f"Schema must have 'target_column' present in the dataset. "
                f"Got: {self.target_col!r}, columns: {list(df.columns)}"
            )
        self.df = df[~df[self.target_col].map(is_blank)].reset_index(drop=True)
        if self.df.empty:
            raise ValueError(f"The column {self.target_col!r} is empty, so there is nothing to recommend.")
        self.rating_range = schema_map.get("rating_range")
        added = (MEAN_RATING, RATING_COUNT) if self.rating_range else ()
        chosen = [c for c in schema_map.get("feature_cols") or [] if c in df.columns and c not in added]
        features = chosen or [c for c in df.columns if c != self.target_col and c not in added]
        if not features:
            raise ValueError("At least one column besides the target is needed.")

        self.kinds = {c: column_kind(self.df[c]) for c in features}
        self.prose = [c for c in features if self.kinds[c] == "choice" and is_prose(self.df[c])]
        others = [c for c in features if c not in self.prose]
        self.comparable = [c for c in others if is_comparable(self.df[c], self.kinds[c])] or others
        self.feature_matrix_ = self._encode(self.comparable)
        if self.rating_range:
            self._learn_ratings()
            self.kinds[MEAN_RATING] = "number"

    def _encode(self, features: List[str]):
        """The rows as numbers. Sparse: 100k rows with 11k categories would need 8.5 GB as a dense matrix."""
        table = pd.DataFrame(index=self.df.index)
        for c in features:
            if self.kinds[c] == "number":
                numbers = pd.Series(self._numbers(c))
                table[c] = numbers.fillna(numbers.median()).fillna(0)
            else:
                table[c] = self.df[c].fillna("").astype(str)
        of_kind = {kind: [c for c in features if self.kinds[c] == kind] for kind in ("number", "choice", "list")}
        encoded = ColumnTransformer([
            ("number", StandardScaler(), of_kind["number"]),
            ("choice", OneHotEncoder(min_frequency=2, handle_unknown="ignore"), of_kind["choice"]),
            *((f"list {c}", CountVectorizer(analyzer=split_values), c) for c in of_kind["list"]),
        ]).fit_transform(table) if features else self._words(self.prose[0])
        return csr_matrix(encoded, dtype=np.float64) if issparse(encoded) else np.nan_to_num(encoded)

    def _learn_ratings(self):
        """
        Expected rating of every row: its own ratings, pulled towards what rows like it get.
        That way one lucky 5 does not beat forty ratings of 4.8, and unrated rows get a fair chance.
        """
        count = self.df[RATING_COUNT].to_numpy(dtype=float)
        mean = self.df[MEAN_RATING].to_numpy(dtype=float)
        rated = count > 0
        prior = np.full(len(self.df), np.mean(self.rating_range))
        if rated.any():
            usual = Ridge(alpha=5.0).fit(self.feature_matrix_[rated], mean[rated], sample_weight=count[rated])
            prior = np.clip(usual.predict(self.feature_matrix_), *self.rating_range)
        own = np.where(rated, mean, 0.0)
        self.df[EXPECTED_RATING] = (prior * RATINGS_TO_TRUST + own * count) / (RATINGS_TO_TRUST + count)

    # --- What can be asked for ---

    @property
    def askable(self) -> List[str]:
        """The columns worth offering as requirements."""
        return [*self.comparable, *([MEAN_RATING] if self.rating_range else [])]

    def target_values(self) -> List[str]:
        """Everything that can be recommended."""
        return self._remember("target values", lambda: options(self.df[self.target_col], "choice"))

    def choices(self, column: str) -> List[str]:
        """The values a column that is not a number offers."""
        return self._remember(("choices", column), lambda: options(self.df[column], self.kinds[column]))

    def span(self, column: str) -> Optional[Tuple[float, float]]:
        """The lowest and highest value of a numeric column, or None when it is empty."""
        numbers = self._numbers(column)
        return None if np.isnan(numbers).all() else (float(np.nanmin(numbers)), float(np.nanmax(numbers)))

    def fits(self, wanted: Optional[Dict[str, Any]] = None) -> np.ndarray:
        """Whether each row meets every requirement."""
        return self._meet(self._known(wanted))[1]

    def numbers_where(self, column: str, wanted: Optional[Dict[str, Any]] = None) -> np.ndarray:
        """The values of a numeric column in the rows that meet every requirement."""
        numbers = self._numbers(column)
        return numbers[self.fits(wanted) & ~np.isnan(numbers)]

    # --- Recommending ---

    def recommend(
        self,
        wanted: Optional[Dict[str, Any]] = None,
        n: int = 10,
        *,
        like: Optional[str] = None,
        prefer: Optional[Dict[str, str]] = None,
        worst: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        The n best target values as {"value", "score", "matches_all", "facts"}, best first.

        wanted:  requirements per column, see the top of this file
        like:    a target value; rows similar to its row score higher, and it is left out itself
        prefer:  {column: "low" or "high"} for numbers that are better the lower or higher they are
        worst:   put the lowest quality first

        The score runs from 0 to 1. A row that misses a requirement always scores below the rows that meet
        every one of them; within that, similarity, preferences and quality decide. Closeness to a number is
        a matter of degree, so it never counts as missed. Rows that meet none of the requirements are left
        out. When nothing is asked for there is nothing to match: the score is None, and quality decides, or
        else how common a value is.
        """
        wanted = self._known(wanted)
        prefer = {c: end for c, end in self._known(prefer).items() if self.kinds[c] == "number"}
        targets = self._remember("targets", lambda: self.df[self.target_col].astype(str).str.strip())
        usable = np.ones(len(self.df), dtype=bool)
        likeness: Dict[str, Fit] = {}
        if like is not None:
            same = (targets.str.lower() == str(like).strip().lower()).to_numpy()
            if not same.any():
                raise ValueError(f"There is no “{like}” to compare with.")
            seed = self.df.iloc[int(np.flatnonzero(same)[0])]
            likeness = {c: self._fit(c, seed[c]) for c in self.comparable if not is_blank(seed[c])}
            likeness |= {c: self._fit_words(c, int(np.flatnonzero(same)[0])) for c in self.prose if not is_blank(seed[c])}
            usable = ~same

        fits, meets_all, met = self._meet(wanted)
        fit = np.mean(fits, axis=0) if fits else np.ones(len(self.df))
        usable &= fit > 0
        if not usable.any():
            return []
        peers = self._peers(fit, usable, n)

        parts = []
        if likeness:
            parts.append((SIMILARITY_WEIGHT, np.mean([f for f, _ in likeness.values()], axis=0)))
        if prefer:
            parts.append((PREFERENCE_WEIGHT, np.mean([self._standing(c, v, peers) for c, v in prefer.items()], axis=0)))
        quality = self._quality(peers)
        if quality is not None:
            parts.append((QUALITY_WEIGHT, 1 - quality if worst else quality))

        score = fit
        if parts:
            extra = sum(w * values for w, values in parts) / sum(w for w, _ in parts)
            # At most 1/len(fits), or a row that misses two requirements could overtake one that misses one.
            room = min(0.6 if likeness else 0.35, 1 / len(fits)) if fits else 1.0
            score = fit * (1 - room + room * extra)
        full, partial = usable & meets_all, usable & ~meets_all
        if full.any() and partial.any():  # nearly meeting a requirement is still missing it
            score = np.where(partial, score * min(1, 0.99 * score[full].min() / score[partial].max()), score)

        rows = pd.DataFrame({
            "target": targets.to_numpy(), "score": score.round(4), "row": np.arange(len(self.df)), "meets_all": meets_all,
        })[usable]
        rows["common"] = rows.groupby("target")["meets_all"].transform("sum")  # breaks ties
        best = rows.sort_values("score", ascending=False, kind="stable").groupby("target", sort=False).head(ROWS_PER_TARGET)
        # Rows that miss something must not pull down a target that has rows without a miss.
        best = best[best["meets_all"] == best.groupby("target")["meets_all"].transform("first")]
        ranked = best.groupby("target", sort=False).agg(score=("score", "mean"), row=("row", "first"), common=("common", "first"))
        ranked = ranked.sort_values(["score", "common"], ascending=False, kind="stable").head(max(1, int(n)))
        return [
            {
                "value": found.Index,
                "score": round(float(found.score), 4) if fits or likeness or prefer else None,
                "matches_all": bool(meets_all[found.row]),
                "facts": self._facts(found.row, wanted, met, prefer, likeness),
            }
            for found in ranked.itertuples()
        ]

    def _meet(self, wanted: Dict[str, Any]) -> Tuple[List[np.ndarray], np.ndarray, Dict[str, np.ndarray]]:
        """
        How well each row meets each requirement, whether it meets them all, and which ones it meets.
        A plain number is a matter of degree, so it is left out of the last two.
        """
        fits = {column: self._fit(column, value) for column, value in wanted.items()}
        met = {c: fits[c][1] for c, value in wanted.items() if self.kinds[c] != "number" or isinstance(value, dict)}
        meets_all = np.all(list(met.values()), axis=0) if met else np.ones(len(self.df), dtype=bool)
        return [fit for fit, _ in fits.values()], meets_all, met

    def _known(self, asked: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """The part of a request this table has columns for, whatever case they were typed in."""
        names = {c.strip().lower(): c for c in self.kinds}
        found = {names.get(str(k).strip().lower()): v for k, v in (asked or {}).items()}
        return {k: v for k, v in found.items() if k is not None and v not in ([], {}) and not is_blank(v)}

    def _remember(self, key, make):
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def _numbers(self, column: str) -> np.ndarray:
        return self._remember(
            ("numbers", column), lambda: to_numbers(self.df[column]).to_numpy(dtype=float)
        )

    def _cell(self, row: int, column: str) -> Any:
        """A value as it should be shown: whole numbers without decimals, dates as their year."""
        if self.kinds[column] != "number":
            return self.df[column].iat[row]
        number = self._numbers(column)[row]
        return int(number) if number.is_integer() else number  # a blank is not an integer

    def _cells(self, column: str):
        """Which distinct cell each row has, and the lower-case values in each distinct cell."""

        def read():
            codes, cells = pd.factorize(self.df[column].fillna("").astype(str).str.strip().str.lower())
            return codes, [set(split_values(c)) if self.kinds[column] == "list" else {c} - {""} for c in cells]

        return self._remember(("cells", column), read)

    def _fit(self, column: str, value: Any) -> Fit:
        if isinstance(value, dict):
            limits = _limits(value) if self.kinds[column] == "number" else None
            if not limits:
                raise ValueError(f"The filter “{column}” cannot be {value}. A range is for numbers and has a “min”, a “max” or both.")
            return self._fit_range(column, *limits)
        asked = list(value) if isinstance(value, (list, tuple, set)) else [value]
        if self.kinds[column] == "number":
            return self._fit_number(column, asked)
        if self.kinds[column] == "list":
            asked = [part for v in asked for part in split_values(v)]
        asked = {str(v).strip().lower() for v in asked}
        codes, cells = self._cells(column)
        needed = max(1, min(len(asked), max(map(len, cells))))  # one value per cell: any of them will do
        fit = np.array([len(asked & held) / needed for held in cells])[codes]
        return fit, fit >= 1

    def _words(self, column: str):
        """A column of descriptions as TF-IDF vectors of length 1."""
        words = TfidfVectorizer(stop_words="english", max_features=MAX_WORDS, sublinear_tf=True)
        return self._remember(("words", column), lambda: words.fit_transform(self.df[column].fillna("").astype(str)))

    def _fit_words(self, column: str, row: int) -> Fit:
        """How much the descriptions have in common with the one in this row. They never count as the same."""
        words = self._words(column)
        return (words @ words[row].T).toarray().ravel(), np.zeros(len(self.df), dtype=bool)

    def _fit_number(self, column: str, goals: List[Any]) -> Fit:
        numbers = self._numbers(column)
        goals = to_numbers(pd.Series(goals)).dropna()
        if goals.empty:
            return np.zeros(len(numbers)), np.zeros(len(numbers), dtype=bool)
        away = np.min([np.abs(numbers - goal) for goal in goals], axis=0) / (np.nanstd(numbers) or 1.0)
        return np.nan_to_num(np.exp(-0.5 * away**2)), away <= NEARBY

    def _fit_range(self, column: str, low: float, high: float) -> Fit:
        numbers = self._numbers(column)
        outside = np.maximum(np.maximum(low - numbers, numbers - high), 0) / (np.nanstd(numbers) or 1.0)
        inside = outside == 0
        return np.where(inside, 1.0, np.nan_to_num(0.5 * np.exp(-0.5 * outside**2))), inside

    @staticmethod
    def _peers(fit: np.ndarray, usable: np.ndarray, n: int) -> np.ndarray:
        """The rows in the running: those that fit as well as the best few dozen do."""
        size = min(int(usable.sum()), max(int(n), 30))
        return usable & (fit >= np.sort(fit[usable])[-size] - 1e-9)

    def _standing(self, column: str, better: str, peers: np.ndarray) -> np.ndarray:
        """Where each row stands among its peers on this column: 1 is the best of them, 0 the worst."""
        if column == MEAN_RATING and self.rating_range:
            column = EXPECTED_RATING  # a single 5 is not a better rating than forty of 4.8
        numbers = self._numbers(column)
        reference = np.sort(numbers[peers & ~np.isnan(numbers)])
        if not len(reference):
            return np.full(len(numbers), 0.5)
        rank = (np.searchsorted(reference, numbers, "left") + np.searchsorted(reference, numbers, "right")) / 2 / len(reference)
        return np.where(np.isnan(numbers), 0.0, rank if better == "high" else 1 - rank)

    def _quality_columns(self) -> Dict[str, List[str]]:
        """Numeric columns that say how good a row is, by what they measure."""
        groups: Dict[str, List[str]] = {}
        for column, kind in self.kinds.items():
            concept = concept_of(column)
            if kind == "number" and concept and concept.is_quality and column != MEAN_RATING:
                groups.setdefault(concept.name, []).append(column)
        return groups

    def _quality(self, peers: np.ndarray) -> Optional[np.ndarray]:
        """How good each row is, from 0 to 1. None when the table has nothing to judge by."""
        parts = []
        rating = next((c for c in (EXPECTED_RATING, MEAN_RATING) if c in self.df.columns), None)
        if rating:
            ratings = self._numbers(rating)
            low, high = self.rating_range or [np.nanmin(ratings), np.nanmax(ratings)]
            parts.append(np.nan_to_num((ratings - low) / ((high - low) or 1), nan=0.5).clip(0, 1))
        measures = [
            np.mean([self._standing(c, concept_of(c).better, peers) for c in columns], axis=0)
            for columns in self._quality_columns().values()
        ]
        if measures:
            parts.append(np.mean(measures, axis=0))
        return np.mean(parts, axis=0) if parts else None

    def _facts(self, row: int, wanted: dict, met: Dict[str, np.ndarray], prefer: dict, likeness: Dict[str, Fit]) -> List[Dict[str, Any]]:
        """
        What to show next to a result: first what was asked for, with "ok" where a row either meets it or
        does not, then what says most about its quality.
        """
        record = self.df.iloc[row]
        facts = {}
        for column, value in wanted.items():
            shown = self._cell(row, column)
            if self.kinds[column] == "list":
                asked = {part.lower() for v in (value if isinstance(value, list) else [value]) for part in split_values(v)}
                shown = ", ".join([v for v in split_values(shown) if v.lower() in asked] or split_values(shown)[:3])
            facts[column] = {"name": column, "value": "none" if is_blank(shown) else _plain(shown)}
            if column in met:
                facts[column]["ok"] = bool(met[column][row])
        shared = sorted((c for c, (_, ok) in likeness.items() if ok[row]), key=lambda c: self.kinds[c] == "number")
        for column in [*prefer, *shared[:4], *(columns[0] for columns in self._quality_columns().values())]:
            shown = self._cell(row, column)
            if len(facts) < MAX_FACTS and column not in facts and not is_blank(shown):
                facts[column] = {"name": column, "value": ", ".join(split_values(shown)[:3]) if self.kinds[column] == "list" else _plain(shown)}
        if self.rating_range and record[RATING_COUNT] > 0:
            facts.setdefault(MEAN_RATING, {"name": MEAN_RATING, "value": _plain(record[MEAN_RATING])})
            facts[MEAN_RATING]["count"] = int(record[RATING_COUNT])
        return list(facts.values())
