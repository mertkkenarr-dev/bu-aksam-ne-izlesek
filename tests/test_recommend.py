import pandas as pd
import pytest

import ease
import evaluate as ev
from recommend import is_film
from titles import clean_turkish, tidy


def test_series_and_shorts_are_not_films():
    types = pd.DataFrame({"movie_id": [1, 2, 2, 3, 4, 5], "typeLabel": ["film", "film", "miniseries", None, "film series", "short film"]})
    assert is_film(types).to_dict() == {1: True, 2: False, 3: True, 4: True, 5: False}


def test_titles_read_naturally():
    assert tidy("Godfather, The (1972)") == "The Godfather (1972)"
    assert tidy("Amelie (Fabuleux destin, Le) (2001)") == "Amelie (Fabuleux destin, Le) (2001)"
    assert tidy("Heat (1995)") == "Heat (1995)"


def test_wikipedia_notes_are_removed_from_turkish_names():
    assert clean_turkish("Titanik (1997 filmi)") == "Titanik"
    assert clean_turkish("Baba") == "Baba" and clean_turkish(None) is None


def test_ease_never_learned_from_judged_people():
    train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id"])
    held = ease.holdout_users(train)
    assert (train.user_id % 10 > 1).all() and len(set(held)) == ease.HOLDOUT_USERS


def test_only_solid_films_from_the_chosen_years_are_offered():
    import numpy as np
    from recommend import Recommender
    maker = Recommender()
    even = np.full(len(maker.year), 0.5)
    rows = maker.pick(even, np.array([], int), 50, 1, since=1990)
    assert len(rows) == len(set(rows)) == 50
    assert (maker.year[rows] >= 1990).all() and (maker.films.rated[rows] >= 100).all() and maker.worth_offering[rows].all()
    assert maker.pick(even, np.array([], int), 5, 1, since=2100) == []


def test_doubt_lowers_little_known_films_most():
    import numpy as np
    from recommend import with_doubt
    few, many = with_doubt(np.array([0.9, 0.9]), np.array([100, 40_000]))
    assert few < 0.2 and 0.85 < many < 0.9


def test_crowd_prices_keep_every_film_under_its_share():
    import numpy as np
    from crowd import crowd_prices
    rng = np.random.default_rng(0)
    score = rng.normal(size=(4_000, 40)) * 0.1
    score[:, 0] += 0.5
    price = crowd_prices(score, 0.10)
    before, after = (np.bincount((score - p).argmax(1), minlength=40).max() / 4_000 for p in (0, price))
    assert before > 0.9 and after <= 0.105
    assert price[0] > 0 and (price >= 0).all()
