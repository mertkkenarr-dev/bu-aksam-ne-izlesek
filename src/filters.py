"""What a visitor can ask for tonight. A film whose answer is unknown never passes the filter that needs it."""

import numpy as np
import pandas as pd

import evaluate as ev

MOODS = ("funny", "warm", "romantic", "exciting", "tense", "scary", "thoughtful")
SENSITIVE = ("gore", "sex", "sexual_violence", "suicide", "child_animal_harm")
LANGUAGES = ("english", "other")
ENGLISH = "Q1860"
FLAGS = {"no_tears": ("tearful", "no", "yes"), "happy": ("ending", "happy", "sad"), "easy": ("effort", "easy", "focus")}
# Only 59% of slow films are labelled slow, so the wish lowers them a little instead of removing them.
SLOW_COST = -np.log(0.85)


def chosen(request: dict, key: str, allowed) -> list[str]:
    values = request.get(key) or []
    if not isinstance(values, list) or not set(values) <= set(allowed):
        raise ValueError(f"unknown value for {key}")
    return values


class Filters:
    def __init__(self, index: pd.Index, genres: pd.Series, year: np.ndarray, minutes: np.ndarray):
        self.index, self.year, self.minutes = index, year, minutes
        labels = pd.read_parquet(ev.P / "labels.parquet")
        self.labels = {name: index.isin(part.movie_id) for name, part in labels.groupby(["question", "label"])}
        self.answered = {q: index.isin(part.movie_id) for q, part in labels[labels.label != "unknown"].groupby("question")}
        # A film without sensitive content has no row for that question, so "not labelled at all" must be told apart.
        self.checked = index.isin(labels.movie_id) & ~self.labels["sensitive", "unknown"]
        pairs = genres.explode().dropna()
        self.genres = {name: index.isin(part.index) for name, part in pairs.groupby(pairs)}
        facts = pd.read_parquet(ev.P / "facts.parquet")
        spoken = facts[facts.kind == "language"]
        english = index.isin(spoken.movie_id[spoken.value == ENGLISH])
        self.language = {"english": english, "other": index.isin(spoken.movie_id) & ~english}
        train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["movie_id", "rating"])
        self.stars = train.groupby("movie_id").rating.mean().reindex(index).to_numpy()

    def masks(self, request: dict) -> dict[str, np.ndarray]:
        """One mask per wish, so the page can tell which wish removes the most."""
        result = {}
        if moods := chosen(request, "moods", MOODS):
            result["moods"] = np.any([self.labels["mood", m] for m in moods], axis=0)
        for flag, (question, wanted, unwanted) in FLAGS.items():
            if request.get(flag):
                result[flag] = self.labels[question, wanted] & ~self.labels[question, unwanted]
        for kind in chosen(request, "avoid", SENSITIVE):
            result[f"avoid:{kind}"] = self.checked & ~self.labels["sensitive", kind]
        if wanted := chosen(request, "genres", self.genres):
            result["genres"] = np.any([self.genres[g] for g in wanted], axis=0)
        if unwanted := chosen(request, "not_genres", self.genres):
            result["not_genres"] = ~np.any([self.genres[g] for g in unwanted], axis=0)
        if request.get("stars"):
            result["stars"] = self.stars >= float(request["stars"])
        if request.get("language"):
            if request["language"] not in LANGUAGES:
                raise ValueError("unknown language")
            result["language"] = self.language[request["language"]]
        if request.get("minutes"):
            result["minutes"] = self.minutes <= float(request["minutes"])  # an unknown running time never passes
        return result

    def cost(self, request: dict) -> np.ndarray:
        return SLOW_COST * self.labels["pace", "slow"] if request.get("not_slow") else np.zeros(len(self.index))
