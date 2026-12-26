from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD

# Averages based on few ratings are pulled towards the overall average, as if they had this many more.
RATINGS_TO_TRUST = 5
SIMILAR_USERS = 20
MAX_FACTORS = 50
RATING_WEIGHT, RELEVANCE_WEIGHT = 0.6, 0.4


class CollaborativeFilteringRecommender:
    """
    Recommends items to a person from everyone's ratings.

    An item's score combines the rating this person would probably give it (item and user averages plus
    latent factors) with how much people who deal with the same items as this person deal with it.
    """

    def __init__(self):
        self.ratings = None  # users x items; NaN where a user has not rated the item
        self.predicted = None  # the same shape, every cell filled
        self.usual = None  # what an average user would give each item
        self.user_features = None
        self.item_features = None

    @property
    def user_ids(self) -> pd.Index:
        return self.ratings.index

    @property
    def item_ids(self) -> pd.Index:
        return self.ratings.columns

    def fit(self, df: pd.DataFrame, schema_map: dict):
        """`schema_map` names the 'user_id', 'item_id' and 'rating' columns."""
        self.fit_ratings(
            df.pivot_table(index=schema_map["user_id"], columns=schema_map["item_id"], values=schema_map["rating"])
        )

    def fit_ratings(self, ratings: pd.DataFrame):
        self.ratings = ratings
        overall = np.nanmean(ratings.to_numpy(dtype=float))
        item_offset = (ratings - overall).sum() / (ratings.notna().sum() + RATINGS_TO_TRUST)
        self.usual = overall + item_offset
        left = ratings - self.usual
        user_offset = left.sum(axis=1) / (ratings.notna().sum(axis=1) + RATINGS_TO_TRUST)
        baseline = self.usual.to_numpy()[None, :] + user_offset.to_numpy()[:, None]

        # What the averages do not explain, as latent factors. "Not rated" means "as expected".
        surprise = np.nan_to_num(ratings.to_numpy(dtype=float) - baseline)
        factors = min(MAX_FACTORS, min(surprise.shape) - 1)
        if factors >= 1:
            svd = TruncatedSVD(n_components=factors, random_state=42)
            self.user_features, self.item_features = svd.fit_transform(surprise), svd.components_
        else:
            self.user_features, self.item_features = np.zeros((len(ratings), 1)), np.zeros((1, ratings.shape[1]))
        self.predicted = baseline + self.user_features @ self.item_features

    def _relevance(self, row: int) -> np.ndarray:
        """How much the users most like this one deal with each item, from 0 to 1."""
        rated = self.ratings.notna().to_numpy(dtype=float)
        alike = rated @ rated[row] / np.sqrt(rated.sum(axis=1) * rated[row].sum()).clip(1e-9)
        alike[row] = 0
        nearest = np.argsort(-alike, kind="stable")[:SIMILAR_USERS]
        relevance = alike[nearest] @ rated[nearest]
        relevance[rated[row] > 0] = 0
        return relevance / (relevance.max() or 1)

    def judge(self, user_id) -> Tuple[np.ndarray, np.ndarray]:
        """
        For every item its score for this person, from 0 to 1 and NaN when they rated it already, and the rating
        they would probably give it. Someone without ratings is judged like everyone.
        """
        ratings = self.ratings.to_numpy(dtype=float)
        low, high = np.nanmin(ratings), np.nanmax(ratings)
        known = user_id in self.user_ids
        row = self.user_ids.get_loc(user_id) if known else None
        expected = np.clip(self.predicted[row] if known else self.usual.to_numpy(), low, high)
        score = (expected - low) / ((high - low) or 1)
        if known:
            score = RATING_WEIGHT * score + RELEVANCE_WEIGHT * self._relevance(row)
            score[~np.isnan(ratings[row])] = np.nan
        return score, expected

    def recommend(self, user_id, n: int = 10) -> List[Dict[str, Any]]:
        """
        The best n items this person has not rated yet, as {"item_id", "score", "facts"}.
        Someone without ratings gets the items everyone rates best.
        """
        score, expected = self.judge(user_id)
        ratings = self.ratings.to_numpy(dtype=float)
        order = [i for i in np.argsort(-score, kind="stable")[: max(1, int(n))] if not np.isnan(score[i])]
        return [
            {
                "item_id": str(self.item_ids[i]),
                "score": round(float(score[i]), 4),
                "facts": [
                    {"name": "predicted_rating", "value": round(float(expected[i]), 1)},
                    {
                        "name": "mean_rating",
                        "value": round(float(np.nanmean(ratings[:, i])), 2),
                        "count": int((~np.isnan(ratings[:, i])).sum()),
                    },
                ],
            }
            for i in order
        ]
