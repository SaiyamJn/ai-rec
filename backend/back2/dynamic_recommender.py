"""
The trained recommenders as an MLflow model.

A saved model is the table it learned from and a description of its columns. Fitting takes well under a
second for typical tables and the API keeps loaded models in memory, so it is fitted again when loaded.
That way models saved by an earlier version also get the current scoring.
"""
import json
from functools import cached_property
from typing import Any, Dict, List, Optional

import mlflow.pyfunc
import numpy as np
import pandas as pd

from Collaborative import CollaborativeFilteringRecommender
from columns import is_blank, label_and_unit, options, rating_labels
from Content import ContentBasedRecommender
from ParameterDriven import MEAN_RATING, RATING_COUNT, ParameterDrivenRecommender

NEEDS = {"content": "item_title", "collaborative": "user_id"}  # what a request must have, by model type

# The artifact that holds the table in models saved by earlier versions.
_EARLIER_TABLES = {"content": "cb_data", "parameter_driven": "pd_data", "hybrid": "pd_data", "collaborative": "cf_pivot"}


def join_ratings(content: pd.DataFrame, schema: dict, ratings: pd.DataFrame, ratings_schema: dict) -> pd.DataFrame:
    """The content table with each item's mean rating and number of ratings."""
    per_item = ratings.groupby(ratings_schema["item_id"])[ratings_schema["rating"]].agg(["mean", "count"])
    ids = content[schema["item_id"]]
    return content.assign(**{MEAN_RATING: ids.map(per_item["mean"]), RATING_COUNT: ids.map(per_item["count"]).fillna(0)})


def name_columns(schemas: Dict[str, dict]) -> List[str]:
    """Columns with ids and names. They must be read as text: "001" is not 1."""
    keys = ("item_id", "item_title", "target_column", "user_id")
    return [schema[key] for schema in schemas.values() for key in keys if schema.get(key)]


def target_column(schema: dict) -> Optional[str]:
    """The column whose values get recommended."""
    return schema.get("target_column") or schema.get("item_title") or schema.get("item_id")


def fit_model(model_type: str, table: pd.DataFrame, schemas: Dict[str, dict]):
    """
    Fits the recommender for a model type. `table` holds the ratings for "collaborative", the items for the
    other types; "hybrid" expects the result of join_ratings.
    """
    schema, ratings_schema = schemas.get("content", {}), schemas.get("interaction", {})
    names = {schema.get("item_id"), schema.get("item_title"), target_column(schema)}
    features = schema.get("feature_cols") or [c for c in table.columns if c not in names]
    if model_type == "content":
        model = ContentBasedRecommender()
        model.fit(table, {**schema, "feature_cols": features})
    elif model_type == "collaborative":
        model = CollaborativeFilteringRecommender()
        model.fit(table, ratings_schema)
    elif model_type in ("parameter_driven", "hybrid"):
        model = ParameterDrivenRecommender()
        model.fit(table, {
            "target_column": target_column(schema),
            "feature_cols": [c for c in features if c != target_column(schema)],
            "rating_range": ratings_schema.get("rating_range"),
        })
    else:
        raise ValueError(f"Unknown model type: {model_type!r}")
    model.labels = rating_labels(ratings_schema.get("rating"))
    return model


class MLflowRecommenderWrapper(mlflow.pyfunc.PythonModel):
    """Loads a saved model of any type and answers requests in one format."""

    def load_context(self, context):
        """Called by MLflow when the model is loaded."""
        with open(context.artifacts["model_type_config"]) as f:
            config = json.load(f)
        self.model_type = config["model_type"]
        schemas = config["schemas"]
        path = context.artifacts.get("table") or context.artifacts[_EARLIER_TABLES[self.model_type]]
        if path.endswith(".pkl"):  # an earlier collaborative model: ratings as a users x items table
            self.model = CollaborativeFilteringRecommender()
            self.model.fit_ratings(pd.read_pickle(path))
            self.model.labels = rating_labels(None)
        else:
            table = pd.read_csv(path, dtype={c: str for c in name_columns(schemas)}, low_memory=False)
            self.model = fit_model(self.model_type, table, schemas)

        self.title_of = schemas.get("interaction", {}).get("item_names", {})  # by item id
        self.id_of = {}  # by title
        self.id_column = schemas.get("interaction" if self.model_type == "collaborative" else "content", {}).get("item_id")
        columns = [self.id_column, self.title_column]
        if all(columns):
            pairs = self.model.df.dropna(subset=columns).astype({c: str for c in columns})[::-1]  # the first row wins
            ids, titles = (pairs[c].str.strip() for c in columns)
            self.title_of, self.id_of = dict(zip(ids, titles)), dict(zip(titles, ids))

    @cached_property
    def engine(self) -> Optional[ParameterDrivenRecommender]:
        """What answers wishes about the items. None when a model only knows who rated them."""
        if self.model_type != "content":
            return None if self.model_type == "collaborative" else self.model
        engine, schema = ParameterDrivenRecommender(), self.model.schema_map
        engine.fit(self.model.df, {
            "target_column": schema["item_title"], "feature_cols": [c for c in schema["feature_cols"] if c != schema["item_title"]],
        })
        return engine

    @property
    def title_column(self) -> Optional[str]:
        """The column that names the items, or None when a model only knows their ids."""
        if self.model_type == "content":
            return self.model.schema_map["item_title"]
        return None if self.model_type == "collaborative" else self.model.target_col

    def titles(self) -> List[str]:
        """Every item this model knows, by name where it has one."""
        if self.title_column:
            return options(self.model.df[self.title_column], "choice")
        return [self.title_of.get(str(item), str(item)) for item in self.model.item_ids]

    def unknown_filters(self, wanted: Optional[Dict[str, Any]]) -> List[str]:
        """The filters this model has no column for."""
        known = {column.strip().lower() for column in getattr(self.model, "kinds", {})}
        return [name for name in wanted or {} if name.strip().lower() not in known]

    def recommend(
        self,
        *,
        item_title: Optional[str] = None,
        user_id: Optional[str] = None,
        wanted: Optional[Dict[str, Any]] = None,
        prefer: Optional[Dict[str, str]] = None,
        worst: bool = False,
        n: int = 10,
        about: Optional[List[str]] = None,
        without: Optional[List[str]] = None,
        taste: Optional[Dict[str, float]] = None,
        freely: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Ranked results as {"item_id", "title", "score", "facts", ...}. Content models need an item_title and
        collaborative models a user_id; the others take any mix of an item_title, `wanted`, `prefer`, `about`, `without`
        and `taste`, which is by item id here (see ParameterDrivenRecommender.recommend). `freely` is for the dataset
        agent: content models then take all of that too, and collaborative models answer for everyone without a user_id.
        """
        asked = item_title if self.model_type == "content" else user_id
        if self.model_type in NEEDS and is_blank(asked) and not freely:
            raise ValueError(f"A {self.model_type} project needs the parameter {NEEDS[self.model_type]}.")
        wishes = wanted or prefer or about or without or taste or worst or is_blank(asked)
        if self.model_type == "collaborative" or (self.model_type == "content" and not (freely and wishes)):
            found = self.model.recommend(str(asked), n)
            found = [{"title": self.title_of.get(r["item_id"], r["item_id"]), **r} for r in found]
        else:
            like = None if is_blank(item_title) else item_title
            found = self.engine.recommend(
                wanted, n, like=like, prefer=prefer, worst=worst, about=about, without=without,
                taste=taste and self._taste_by_row(taste),
            )
            found = [{"item_id": self.id_of.get(r["value"], r["value"]), "title": r["value"], **r} for r in found]
        for fact in (fact for r in found for fact in r["facts"]):
            fact["label"], fact["unit"] = self.model.labels.get(fact["name"]) or label_and_unit(fact["name"])
        return found

    def _taste_by_row(self, taste: Dict[str, float]) -> np.ndarray:
        """What somebody would think of each row of the engine's table. Items nobody rated count as average."""
        titles = self.engine.df[self.engine.target_col].astype(str).str.strip()
        ids = titles.map(self.id_of).fillna(titles)
        return ids.map(taste).where(ids.isin(taste.keys()), np.nanmean(list(taste.values()))).to_numpy(dtype=float)

    def predict(self, context, model_input):
        """MLflow's own entry point: a table with one request per row, with `recommend`'s arguments as columns."""
        return [self.recommend(**request) for request in pd.DataFrame(model_input).to_dict("records")]
