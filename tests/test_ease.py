import numpy as np
import pandas as pd
from scipy import sparse

import baselines as bl
import ease


def test_solution_matches_one_ridge_regression_per_film():
    x = np.random.default_rng(0).random((60, 6)).astype(np.float32)
    weights = ease.solve(ease.gram(sparse.csr_matrix(x)), 2.0)
    for film in range(6):
        others = np.delete(np.arange(6), film)
        a = x[:, others]
        expected = np.linalg.solve(a.T @ a + 2.0 * np.eye(5), a.T @ x[:, film])
        assert np.allclose(weights[others, film], expected, atol=1e-3)
        assert weights[film, film] == 0


def test_score_reads_the_right_cells():
    x = sparse.random(50, 6, 0.4, format="csr", random_state=0, dtype=np.float32)
    weights = np.random.default_rng(1).random((6, 6)).astype(np.float32)
    people, films = np.array([49, 0, 7, 7]), np.array([5, 1, 0, 3])
    assert np.allclose(ease.score(x, weights, people, films), (x @ weights)[people, films])


def test_dislikes_push_down_in_signed_input():
    films = bl.Films(pd.Index([10, 20]), np.ones(2), np.ones(2), 0.5, {})
    answers = pd.DataFrame({"user_id": [1, 1], "movie_id": [10, 20], "rating": [5.0, 1.0]})
    _, x = ease.encode(answers, films, "signed", np.array([3.5, 3.5]))
    assert x[0, 0] > 0 > x[0, 1]


def test_block_size_does_not_change_the_answer(monkeypatch):
    x = sparse.random(80, 7, 0.5, format="csr", random_state=2, dtype=np.float32)
    whole = ease.solve(ease.gram(x), 1.0, 0.5)
    monkeypatch.setattr(ease, "BLOCK", 3)
    assert np.allclose(ease.solve(ease.gram(x), 1.0, 0.5), whole, atol=1e-5)
