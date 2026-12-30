"""Score any recommendation method on the fixed test.

A method receives the candidate films WITHOUT their ratings and returns one score per row.
In each case the film with the highest score is the recommendation; the hidden ratings then judge it.
"""

import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
SPLIT = P / "split"
OPENED = ROOT / "docs" / "final_test_opened.json"

LIKED, DISLIKED = 4.0, 2.0
MAIN_ANSWERS = 10          # the headline result uses ten answers per person
REQUIRED_GAIN = 0.05       # fixed on 2026-12-29, before any model was built
TIE_SEED, BOOTSTRAP_SEED, N_BOOTSTRAP = 7, 11, 1000

Method = Callable[[pd.DataFrame], np.ndarray]


def open_final_test(reason: str) -> None:
    """Allow the test users to be read. Works once: the marker file must not exist yet."""
    with OPENED.open("x") as file:
        json.dump({"opened_at": datetime.now(timezone.utc).isoformat(), "reason": reason}, file)


def load(group: str, table: str) -> pd.DataFrame:
    if group == "test" and not OPENED.exists():
        raise PermissionError("The final test is locked until every choice is frozen (stage 10)")
    return pd.read_parquet(SPLIT / f"{group}_{table}.parquet")


def load_answers(group: str, n_answers: int = MAIN_ANSWERS) -> pd.DataFrame:
    answers = load(group, "answers")
    return answers[answers.position < n_answers].drop(columns="position")


def recommend(cases: pd.DataFrame, method: Method) -> pd.DataFrame:
    """Return the chosen row of every case, judged against the hidden ratings."""
    visible = cases.drop(columns=[c for c in cases if c.startswith("rating")])
    scores = np.asarray(method(visible), dtype=float)
    if scores.shape != (len(cases),) or np.isnan(scores).any():
        raise ValueError("A method must return one number for every candidate row")
    # Equal scores are settled at random; settling them by file order can fake a good result.
    luck = np.random.default_rng(TIE_SEED).random(len(cases))
    order = np.lexsort((luck, scores, cases.case))
    is_last = np.append(np.diff(cases.case.to_numpy()[order]) != 0, True)
    chosen = cases.iloc[order[is_last]].reset_index(drop=True)
    ratings = chosen[[c for c in chosen if c.startswith("rating")]]
    chosen["success"] = (ratings >= LIKED).all(axis=1)
    chosen["bad"] = (ratings <= DISLIKED).any(axis=1)
    return chosen


def _weights(chosen: pd.DataFrame):
    """Resample people, not cases: one person can appear in several pairs."""
    columns = [c for c in ("user_a", "user_b") if c in chosen]
    codes, users = pd.factorize(chosen[columns].to_numpy().ravel())
    codes = codes.reshape(-1, len(columns))
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    for _ in range(N_BOOTSTRAP):
        counts = np.bincount(rng.integers(0, len(users), len(users)), minlength=len(users))
        yield counts[codes].prod(axis=1)


def rate(chosen: pd.DataFrame, column: str = "success") -> tuple[float, float, float]:
    values = chosen[column].to_numpy(float)
    draws = [np.average(values, weights=w) for w in _weights(chosen)]
    return values.mean(), *np.quantile(draws, [0.025, 0.975])


def gain(chosen: pd.DataFrame, baseline: pd.DataFrame) -> tuple[float, float, float]:
    """Difference in success between two methods on the same cases."""
    if not chosen.case.equals(baseline.case):
        raise ValueError("Both methods must be judged on the same cases")
    return rate(chosen.assign(difference=chosen.success.astype(float) - baseline.success), "difference")


def passes(result: tuple[float, float, float]) -> bool:
    value, low, _ = result
    return value >= REQUIRED_GAIN and low > 0


def taste_similarity(answers: pd.DataFrame, pairs: pd.DataFrame) -> pd.Series:
    """Compare two people's genre preferences, using only the answers they gave."""
    genres = pd.read_parquet(P / "movies.parquet", columns=["movie_id", "genres"]).explode("genres").dropna()
    centred = answers.assign(value=answers.rating - answers.groupby("user_id").rating.transform("mean"))
    profile = centred.merge(genres, on="movie_id").pivot_table(index="user_id", columns="genres", values="value",
                                                               aggfunc="sum", fill_value=0)
    unit = profile.div(np.linalg.norm(profile, axis=1), axis=0).fillna(0)
    cases = pairs.drop_duplicates("case")
    a, b = (unit.reindex(cases[c], fill_value=0).to_numpy() for c in ("user_a", "user_b"))
    return pd.Series((a * b).sum(axis=1), index=cases.case.to_numpy())


def diversity(movie_ids: pd.Series) -> dict[str, float]:
    counts = movie_ids.value_counts()
    return {"different_films": len(counts), "top10_share": counts.head(10).sum() / counts.sum()}
