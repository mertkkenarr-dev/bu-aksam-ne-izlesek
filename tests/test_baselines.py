import numpy as np
import pandas as pd
from scipy import sparse

import baselines as bl
import evaluate as ev


def toy():
    vectors = {"tags": bl.unit_rows(sparse.csr_matrix(np.array([[1, 0], [1, 0.2], [0, 1], [0.6, 0.6]], float)))}
    films = bl.Films(pd.Index([10, 20, 30, 40]), np.array([8., 5, 5, 9]), np.array([10., 10, 10, 10]), 0.6, vectors)
    answers = pd.DataFrame({"user_id": [1, 1, 2, 2], "movie_id": [10, 30, 10, 30], "rating": [5., 1, 1, 5]})
    return films, answers


def test_liked_films_pull_and_disliked_push():
    films, answers = toy()
    table = bl.features(bl.describe(answers, films), films, [1, 2], [20, 20])
    assert table.tags[0] > 0 > table.tags[1]


def test_own_rating_is_removed_from_quality():
    films, _ = toy()
    assert films.quality(np.array([0]), 1.0, 1.0)[0] < films.quality(np.array([0]))[0]


def test_midpoint_of_unit_profiles_ranks_like_the_mean_of_similarities():
    films, answers = toy()
    people, vectors = bl.describe(answers, films), films.vectors["tags"]
    middle = bl.unit_rows(people.profiles["tags"][[0]] * 0.7 + people.profiles["tags"][[1]] * 0.7)
    each = people.profiles["tags"].dot(vectors.T).toarray()
    assert (np.argsort(middle.dot(vectors.T).toarray()[0]) == np.argsort(each.sum(axis=0))).all()


def test_pooled_joins_both_peoples_answers():
    _, answers = toy()
    both = bl.pooled(answers, pd.DataFrame({"case": [7, 7], "user_a": [1, 1], "user_b": [2, 2], "movie_id": [20, 40]}))
    assert len(both) == 4 and set(both.user_id) == {7}


def test_unknown_film_is_an_error():
    films, _ = toy()
    try:
        films.rows([99])
    except KeyError:
        return
    raise AssertionError("unknown films must not be scored silently")


def test_left_out_people_leave_no_trace_in_film_facts():
    train = pd.read_parquet(ev.SPLIT / "train.parquet").head(400_000)
    out = train.user_id.unique()[::2]
    a = bl.load_films(train, without=out)
    b = bl.load_films(train.assign(rating=train.rating.where(~train.user_id.isin(out), 0.5)), without=out)
    assert (a.liked == b.liked).all() and a.rated.sum() == (~train.user_id.isin(out)).sum()
