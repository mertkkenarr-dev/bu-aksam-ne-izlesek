"""Answers in the form the page collects them: films a person loves, and at most two that are not for them."""

import numpy as np
import pandas as pd

import ease
import evaluate as ev

LOVED, NOT_FOR_ME = 4.5, 1.5         # the two kinds of tap
MAX_NOT_FOR_ME, DISLIKE_BELOW = 2, 2.5
ASKED, TARGETS = 20, 20


def as_page(answers: pd.DataFrame) -> pd.DataFrame:
    """Keep the loved films and the first two dislikes; everything in between is never told to the page."""
    loved = answers[answers.rating >= ev.LIKED]
    nope = answers[answers.rating <= DISLIKE_BELOW].groupby("user_id").head(MAX_NOT_FOR_ME)
    nope = nope[nope.user_id.isin(loved.user_id)]
    table = pd.concat([loved.assign(rating=LOVED), nope.assign(rating=NOT_FOR_ME)])
    return table[["user_id", "movie_id", "rating"]].sort_values(["user_id", "movie_id"]).reset_index(drop=True)


def practice(train: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Held-out training people: what the page would hear, and up to twenty other films to predict."""
    some = train[train.user_id.isin(ease.holdout_users(train))].copy()
    some["key"] = np.random.default_rng(21).random(len(some))
    some = some.sort_values(["user_id", "key"])
    position = some.groupby("user_id").cumcount()
    shown = as_page(some[position < ASKED])
    target = some[(position >= ASKED) & (position < ASKED + TARGETS) & some.user_id.isin(shown.user_id)]
    return shown, target[["user_id", "movie_id", "rating"]]


def visitors(group: str, rated: pd.Series, n: int, seed: int = 0) -> pd.DataFrame:
    """People tapping through the page: 5 to 15 loved films, well-known ones more often, and up to two dislikes. No test of accuracy:
    their other ratings are not a fair sample any more. For learning and checking repetition only."""
    if group == "tune":
        solo = ev.load("tune", "solo").rename(columns={"user_a": "user_id", "rating_a": "rating"})
        table = pd.concat([ev.load_answers("tune", 20), solo])[["user_id", "movie_id", "rating"]]
    else:
        table = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
        table = table[table.user_id.isin(ease.holdout_users(table))]
    rng = np.random.default_rng(seed)
    loves = (table.rating >= ev.LIKED).groupby(table.user_id).sum()
    users = rng.choice(loves.index[loves >= 25], n, replace=False)
    table = table[table.user_id.isin(users)].reset_index(drop=True)
    table["key"] = rng.exponential(size=len(table)) / rated.reindex(table.movie_id).clip(lower=1).to_numpy()
    table = table.sort_values(["user_id", "key"])
    parts = []
    for keep, value, most in ((table.rating >= ev.LIKED, LOVED, (5, 16)), (table.rating <= DISLIKE_BELOW, NOT_FOR_ME, (0, 3))):
        part = table[keep]
        limit = pd.Series(rng.integers(*most, n), users)
        parts.append(part[part.groupby("user_id").cumcount().to_numpy() < limit.loc[part.user_id].to_numpy()].assign(rating=value))
    return pd.concat(parts)[["user_id", "movie_id", "rating"]].sort_values(["user_id", "movie_id"]).reset_index(drop=True)
