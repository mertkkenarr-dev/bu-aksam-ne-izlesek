"""What random pairs look like when they answer the way the page asks: only films they love. insight.py compares couples with this."""

import numpy as np
import pandas as pd

import baselines as bl
import ease
import evaluate as ev
from insight import REFERENCE, Teller
from recommend import DOUBT, Recommender
from traits import film_traits

N_PEOPLE, PICKS, LOVED = 3_000, 15, 4.5   # 4.5 is what the page sends for "loved"


def loved_films(maker: Recommender) -> pd.DataFrame:
    """Fifteen loved films from held-out training people, well-known ones more often, as the page would receive them."""
    train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
    train = train[train.user_id.isin(ease.holdout_users(train)) & (train.rating >= ev.LIKED)]
    train = train[train.groupby("user_id").movie_id.transform("size") >= PICKS + 10].reset_index(drop=True)
    rng = np.random.default_rng(0)
    train = train[train.user_id.isin(rng.choice(train.user_id.unique(), N_PEOPLE, replace=False))].copy()
    train["key"] = rng.exponential(size=len(train)) / maker.films.rated[maker.films.rows(train.movie_id)].clip(1)
    picked = train.sort_values(["user_id", "key"]).groupby("user_id").head(PICKS)
    return picked.assign(rating=LOVED)[["user_id", "movie_id", "rating"]]


def main() -> None:
    maker = Recommender(page=True)
    answers = loved_films(maker)
    users = np.random.default_rng(1).permutation(answers.user_id.unique())
    taste = np.concatenate([bl.logit(np.clip(maker.probabilities(answers[answers.user_id.isin(users[i:i + 500])])[1], 1e-6, 1 - 1e-6)).astype(np.float32) for i in range(0, len(users), 500)])
    typical = taste.mean(0)
    taste -= typical
    pairs = np.arange(len(users)).reshape(-1, 2)
    close = Teller.correlate(*(taste[pairs[:, k]][:, maker.worth_offering] for k in (0, 1)))
    # Teller compares honest chances, so the caution about rarely rated films is taken out here too.
    typical = typical + DOUBT / np.sqrt(np.maximum(maker.films.rated, 1))
    # Famous films carry more tags, so "more than usual" must mean more than in other people's picks, not in all ratings.
    picked = np.bincount(maker.films.rows(answers.movie_id), minlength=len(maker.films.index)) / len(answers)
    np.savez(REFERENCE, typical=typical, picked=picked, usual=picked @ film_traits(maker.films.index), cuts=np.quantile(close, [0.2, 0.9]))
    print("cuts", np.quantile(close, [0.2, 0.5, 0.9]).round(3))


if __name__ == "__main__":
    main()
