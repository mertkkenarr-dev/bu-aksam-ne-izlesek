import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import evaluate as ev

SPLIT = ev.SPLIT
films = pd.read_parquet(SPLIT / "films.parquet")
NEW = set(films[films.is_new].movie_id)


def toy():
    return pd.DataFrame({"case": [0, 0, 1, 1], "user_a": [1, 1, 1, 1], "user_b": [2, 2, 3, 3], "movie_id": [10, 11, 10, 12],
                         "rating_a": [4.0, 5.0, 2.0, 4.5], "rating_b": [4.0, 3.5, 5.0, 4.0]})


def test_picks_highest_score_and_judges_both_people():
    chosen = ev.recommend(toy(), lambda c: np.array([1, 0, 1, 0]))
    assert chosen.movie_id.tolist() == [10, 10]
    assert chosen.success.tolist() == [True, False]
    assert chosen.bad.tolist() == [False, True]


def test_method_never_sees_ratings():
    def spy(candidates):
        assert not [c for c in candidates if "rating" in c]
        return np.zeros(len(candidates))
    ev.recommend(toy(), spy)


def test_missing_scores_are_rejected():
    with pytest.raises(ValueError):
        ev.recommend(toy(), lambda c: np.array([1, np.nan, 1, 1]))


def test_ties_are_random_not_first_row():
    n = 4000
    cases = pd.DataFrame({"case": np.repeat(range(n), 2), "user_a": np.repeat(range(n), 2), "movie_id": [1, 2] * n, "rating_a": [5.0, 1.0] * n})
    assert 0.46 < ev.recommend(cases, lambda c: np.zeros(len(c))).success.mean() < 0.54


def test_same_method_has_zero_gain():
    n = 200  # with only a few people a resample can end up with no usable pair
    cases = pd.DataFrame({"case": range(n), "user_a": range(n), "movie_id": 1, "rating_a": [5.0, 1.0] * (n // 2)})
    chosen = ev.recommend(cases, lambda c: np.arange(len(c)))
    assert ev.gain(chosen, chosen) == (0, 0, 0)


def test_threshold():
    assert ev.passes((0.05, 0.01, 0.09))
    assert not ev.passes((0.049, 0.04, 0.06))
    assert not ev.passes((0.06, -0.01, 0.13))


@pytest.mark.skipif(ev.OPENED.exists(), reason="final test already opened")
def test_final_test_is_locked():
    with pytest.raises(PermissionError):
        ev.load("test", "pairs")


# The structure checks below read the test files directly but never look at how any method scores.
@pytest.fixture(scope="module")
def tables():
    return {f"{g}_{t}": pd.read_parquet(SPLIT / f"{g}_{t}.parquet") for g in ("tune", "test")
            for t in ("answers", "solo", "solo_new", "pairs", "pairs_new")}


@pytest.fixture(scope="module")
def train():
    return pd.read_parquet(SPLIT / "train.parquet", columns=["user_id", "movie_id"])


def key(users, movies):
    return users.to_numpy(np.int64) * 1_000_000 + movies.to_numpy(np.int64)


def test_people_groups_do_not_overlap(tables, train):
    train_users = set(train.user_id.unique())
    tune, test = set(tables["tune_answers"].user_id), set(tables["test_answers"].user_id)
    assert not train_users & tune and not train_users & test and not tune & test
    assert all(u % 10 == 1 for u in test)  # stage 1 only looked at ids ending in 0


def test_new_films_appear_only_in_new_film_cases(tables, train):
    assert not set(train.movie_id.unique()) & NEW
    for name, table in tables.items():
        found = set(table.movie_id)
        assert found <= NEW if name.endswith("_new") else not found & NEW


@pytest.mark.parametrize("group", ["tune", "test"])
def test_answers_are_never_also_candidates(tables, group):
    answers = key(tables[f"{group}_answers"].user_id, tables[f"{group}_answers"].movie_id)
    for table in ("solo", "pairs"):
        cases = tables[f"{group}_{table}"]
        for user in [c for c in ("user_a", "user_b") if c in cases]:
            assert not np.isin(key(cases[user], cases.movie_id), answers).any()


@pytest.mark.parametrize("group", ["tune", "test"])
def test_pairs_are_distinct_and_capped(tables, group):
    cases = tables[f"{group}_pairs"].drop_duplicates("case")
    assert not cases.duplicated(["user_a", "user_b"]).any() and (cases.user_a != cases.user_b).all()
    assert pd.concat([cases.user_a, cases.user_b]).value_counts().max() <= 5
    assert tables[f"{group}_pairs"].groupby("case").size().min() >= 10


def test_ratings_match_the_raw_data(tables):
    sample = tables["tune_pairs"].sample(500, random_state=0)
    raw = pd.read_parquet(ev.P / "ratings.parquet", filters=[("user_id", "in", sample.user_b.unique().tolist())])
    joined = sample.merge(raw, left_on=["user_b", "movie_id"], right_on=["user_id", "movie_id"])
    assert len(joined) == 500 and (joined.rating == joined.rating_b).all()
