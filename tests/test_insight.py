import re

import numpy as np
import pytest

import insight
import traits
from traits import TRAITS, TraitFinder


@pytest.fixture
def finder():
    has = np.zeros((40, len(traits.NAMES)), bool)
    has[:6, 0] = True
    return TraitFinder(has, np.full(len(traits.NAMES), 0.05))


def test_a_shared_trait_needs_both_people(finder):
    both = finder.shared(np.array([0, 1, 2, 10, 11, 12]), np.array([3, 4, 5, 20, 21, 22]))
    one = finder.shared(np.array([0, 1, 2, 10, 11, 12]), np.array([30, 31, 32, 20, 21, 22]))
    assert both == [traits.NAMES[0]] and one == []


def test_a_common_trait_is_not_called_special(finder):
    finder.usual[0] = 0.6
    assert finder.shared(np.array([0, 1, 2, 10, 11, 12]), np.array([3, 4, 5, 20, 21, 22])) == []


def test_no_answers_give_no_trait(finder):
    empty = np.array([], int)
    assert finder.own(empty) == [] and finder.shared(empty, empty) == []


def test_the_ending_of_the_recommended_film_is_never_given_away():
    assert TRAITS["twist"].says is None


def test_wording_is_stable_for_the_same_answers_in_any_order():
    options = list(range(7))
    first = insight.Teller.chooser([np.array([3, 1]), np.array([5])], 9)(options)
    assert first == insight.Teller.chooser([np.array([1, 3]), np.array([5])], 9)(options)


@pytest.mark.parametrize("share,text", [(0.34, "her 3 filmden biri"), (0.05, "her 20 filmden biri"), (0.7, "yarısından fazlası"), (0.0, "her 100 filmden biri")])
def test_shares_in_words(share, text):
    assert insight.share_in_words(share) == text


def test_trait_phrases_fit_before_the_word_films():
    for trait in TRAITS.values():
        assert not trait.films.endswith((".", " ", "filmler")) and not re.search(r"[A-Z]", trait.films)
