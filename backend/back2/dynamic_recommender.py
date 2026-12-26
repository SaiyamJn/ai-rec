"""
The trained recommenders as an MLflow model.

A saved model is the table it learned from and a description of its columns. Fitting takes well under a
second for typical tables and the API keeps loaded models in memory, so it is fitted again when loaded.
That way models saved by an earlier version also get the current scoring.
"""
import json
from typing import Any, Dict, List, Optional

import mlflow.pyfunc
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

        # Item ids by recommended value, or titles by item id: whichever the model does not return itself.
        schema = schemas.get("content", {})
        columns = [schema.get("item_id"), schema.get("item_title")]
        if self.model_type in ("parameter_driven", "hybrid"):
            columns = [self.model.target_col, schema.get("item_id")]
        self.names = schemas.get("interaction", {}).get("item_names", {})
        if self.model_type != "collaborative" and all(columns):
            pairs = self.model.df.dropna(subset=columns).astype({c: str for c in columns})
            self.names = dict(zip(pairs[columns[0]].str.strip()[::-1], pairs[columns[1]].str.strip()[::-1]))  # first row wins

    @property
    def title_column(self) -> Optional[str]:
        """The column that names the items, or None when a model only knows their ids."""
        if self.model_type == "content":
            return self.model.schema_map["item_title"]
        return None if self.model_type == "collaborative" else self.model.target_col

    def titles(self) -> List[str]:
        """Every item a request can ask similar ones for."""
        return options(self.model.df[self.title_column], "choice") if self.title_column else []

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
    ) -> List[Dict[str, Any]]:
        """
        Ranked results as {"item_id", "title", "score", "facts", ...}. Content models need an item_title and
        collaborative models a user_id; the others take any mix of an item_title, `wanted` and `prefer`
        (see ParameterDrivenRecommender.recommend).
        """
        if self.model_type in NEEDS:
            asked = item_title if self.model_type == "content" else user_id
            if is_blank(asked):
                raise ValueError(f"A {self.model_type} project needs the parameter {NEEDS[self.model_type]}.")
            found = [{"title": self.names.get(r["item_id"], r["item_id"]), **r} for r in self.model.recommend(str(asked), n)]
        else:
            like = None if is_blank(item_title) else item_title
            found = self.model.recommend(wanted, n, like=like, prefer=prefer, worst=worst)
            found = [{"item_id": self.names.get(r["value"], r["value"]), "title": r["value"], **r} for r in found]
        for fact in (fact for r in found for fact in r["facts"]):
            fact["label"], fact["unit"] = self.model.labels.get(fact["name"]) or label_and_unit(fact["name"])
        return found

    def predict(self, context, model_input):
        """MLflow's own entry point: a table with one request per row, with `recommend`'s arguments as columns."""
        return [self.recommend(**request) for request in pd.DataFrame(model_input).to_dict("records")]
