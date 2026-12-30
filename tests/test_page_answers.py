import numpy as np
import pandas as pd

from page_answers import as_page
from recommend import honest, with_doubt


def test_page_hears_only_loved_films_and_two_dislikes():
    answers = pd.DataFrame({"user_id": [1] * 6 + [2], "movie_id": [1, 2, 3, 4, 5, 6, 7], "rating": [5, 4, 3, 2, 1, 0.5, 1]})
    heard = as_page(answers)
    assert set(heard.user_id) == {1}  # somebody who loved nothing never gets past the first screen
    assert heard.rating.tolist() == [4.5, 4.5, 1.5, 1.5] and heard.movie_id.tolist() == [1, 2, 4, 5]


def test_honest_undoes_the_doubt():
    chance, rated = np.array([0.2, 0.5, 0.9]), np.array([120.0, 5_000.0, 90_000.0])
    assert np.allclose(honest(with_doubt(chance, rated), rated), chance)
