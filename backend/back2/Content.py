from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from columns import column_kind, filled, is_blank, is_comparable, split_values, to_numbers

MAX_WORDS = 10_000  # bounds the vocabulary on large datasets
WORDS_WEIGHT, NUMBERS_WEIGHT = 0.7, 0.3
MAX_FACTS = 5


def _whole_values(text: str) -> List[str]:
    return [value.lower() for value in split_values(text)]


def _is_prose(series: pd.Series) -> bool:
    return filled(series).str.split().str.len().mean() > 4


class ContentBasedRecommender:
    """
    Recommends items similar to a given item.

    Every text column counts the same; inside one that holds a text or several values, rarer words count more
    (TF-IDF). Numbers count by how close they are.
    """

    def __init__(self):
        self.df = None
        self.schema_map = {}
        self.features = []  # the columns items are compared by
        self.words = None  # rows x values, each row of length 1
        self.numbers = None  # rows x numeric columns, in standard deviations; NaN where blank

    def fit(self, df: pd.DataFrame, schema_map: dict):
        """`schema_map` names the 'item_id' and 'item_title' columns and lists the 'feature_cols'."""
        features = [c for c in schema_map.get("feature_cols", []) if c and str(c).strip()]
        if not features:
            raise ValueError("Content model requires at least one feature column; none configured or all empty.")
        missing = [c for c in features if c not in df.columns]
        if missing:
            raise ValueError(f"Feature columns {missing} are not in the dataset. Columns: {list(df.columns)}")
        for key in ("item_id", "item_title"):
            if schema_map.get(key) not in df.columns:
                raise ValueError(f"Schema must have a valid '{key}' column in the dataset. Got: {schema_map.get(key)!r}")

        self.df = df[~df[schema_map["item_id"]].map(is_blank)].reset_index(drop=True)
        self.schema_map = schema_map
        kinds = {c: column_kind(self.df[c]) for c in features}
        features = [c for c in features if is_comparable(self.df[c], kinds[c]) or _is_prose(self.df[c])] or features
        self.features = features
        numeric = [c for c in features if kinds[c] == "number"]
        blocks = [b for b in (self._word_block(c) for c in features if c not in numeric) if b is not None]
        self.words = normalize(hstack(blocks).tocsr()) if blocks else None
        if numeric:
            table = self.df[numeric].apply(to_numbers).to_numpy(dtype=float)
            spread = np.nanstd(table, axis=0)
            self.numbers = (table - np.nanmean(table, axis=0)) / np.where(spread > 0, spread, 1)

    def _word_block(self, column: str):
        """One column as TF-IDF: whole values when they are short, single words when they are sentences."""
        text = self.df[column].fillna("").astype(str)
        if filled(text).empty:
            return None
        sentences = _is_prose(text)
        tfidf = TfidfVectorizer(
            analyzer="word" if sentences else _whole_values,
            stop_words="english" if sentences else None,
            max_features=MAX_WORDS,
            sublinear_tf=True,
        )
        return normalize(tfidf.fit_transform(text))  # normalised per column, so that each one counts the same

    def embeddings(self):
        """Rows as vectors, for the vector index."""
        parts = [] if self.words is None else [self.words * WORDS_WEIGHT]
        if self.numbers is not None:
            parts.append(np.nan_to_num(self.numbers) * NUMBERS_WEIGHT / np.sqrt(self.numbers.shape[1]))
        return hstack(parts).tocsr()

    def recommend(self, item_title, n: int = 10) -> List[Dict[str, Any]]:
        """The n items most similar to the item with this title, as {"item_id", "score", "facts"}."""
        titles = self.df[self.schema_map["item_title"]].astype(str).str.strip()
        same = (titles == str(item_title).strip()).to_numpy()
        if not same.any():
            raise ValueError(f"There is no item called “{item_title}” to compare with.")
        seed = int(np.flatnonzero(same)[0])
        parts = []
        if self.words is not None:
            parts.append((WORDS_WEIGHT, (self.words @ self.words[seed].T).toarray().ravel()))
        if self.numbers is not None:
            close = np.exp(-0.5 * (self.numbers - self.numbers[seed]) ** 2)
            parts.append((NUMBERS_WEIGHT, np.nan_to_num(close).mean(axis=1)))
        score = sum(w * values for w, values in parts) / sum(w for w, _ in parts)
        score[same] = -1
        top = [i for i in np.argsort(-score, kind="stable")[: max(1, int(n))] if score[i] >= 0]
        return [
            {
                "item_id": str(self.df[self.schema_map["item_id"]].iat[i]),
                "score": round(float(min(score[i], 1)), 4),
                "facts": self._shared(seed, i),
            }
            for i in top
        ]

    def _shared(self, seed: int, other: int) -> List[Dict[str, Any]]:
        """What the two items have in common, to show next to a result."""
        facts = []
        for column in self.features:
            a, b = self.df[column].iat[seed], self.df[column].iat[other]
            if is_blank(a) or is_blank(b) or len(str(b).split()) > 4:
                continue
            if str(a).strip().lower() == str(b).strip().lower():
                facts.append({"name": column, "value": b.item() if hasattr(b, "item") else str(b).strip().replace("|", ", ")})
        return facts[:MAX_FACTS]
