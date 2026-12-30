import numpy as np
import pytest

from filters import SENSITIVE
from recommend import Recommender


@pytest.fixture(scope="module")
def maker():
    return Recommender()


def title(maker, movie_id, wishes):
    row = maker.films.rows([movie_id])[0]
    return bool(np.all(list(maker.filters.masks(wishes).values()), axis=0)[row])


def test_known_films_pass_and_fail_as_a_person_would_expect(maker):
    pulp_fiction, amelie = 296, 4973
    assert not title(maker, pulp_fiction, {"avoid": ["gore"]})
    assert title(maker, amelie, {"moods": ["scary", "romantic"], "happy": True, "language": "other"})
    assert not title(maker, amelie, {"genres": ["Horror"]}) and title(maker, amelie, {"not_genres": ["Horror"]})


def test_unknown_or_unlabelled_films_never_pass_a_sensitive_filter(maker):
    f = maker.filters
    for kind in SENSITIVE:
        assert not (f.masks({"avoid": [kind]})[f"avoid:{kind}"] & ~f.checked).any()
    assert (~f.checked & maker.on_offer()).sum() > 0


def test_picks_respect_every_wish_and_the_count_agrees(maker):
    wishes = {"moods": ["funny"], "no_tears": True, "avoid": ["gore", "sex"], "minutes": 100, "stars": 3.5, "not_genres": ["Animation"]}
    none = np.array([], int)
    allowed = np.all([maker.on_offer(), *maker.filters.masks(wishes).values()], axis=0)
    left = maker.count(none, False, 1970, wishes)
    rows = maker.pick(np.full(len(maker.year), 0.5), none, 10_000, 1, wishes=wishes)
    assert allowed[rows].all() and len(rows) == allowed.sum() == left["left"]
    assert all(n > left["left"] for n in left["without"].values())


def test_slow_films_are_lowered_but_not_removed(maker):
    wishes = {"not_slow": True}
    assert maker.filters.masks(wishes) == {} and (maker.filters.cost(wishes) > 0).sum() > 500


def test_wrong_wishes_are_refused(maker):
    for wrong in ({"moods": ["sad ending"]}, {"avoid": "gore"}, {"language": "klingon"}, {"genres": ["Nope"]}):
        with pytest.raises(ValueError):
            maker.filters.masks(wrong)
