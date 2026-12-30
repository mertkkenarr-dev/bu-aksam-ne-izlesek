"""EASE: one ridge regression per film, predicting it from every other film, solved for all films at once.

Steck 2019, https://arxiv.org/abs/1905.03375
"""

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.linalg import blas, lapack

import evaluate as ev

HOLDOUT_USERS, HOLDOUT_SEED, HOLDOUT_MIN = 20_000, 5, 30
BLOCK = 4_000


def holdout_users(train: pd.DataFrame) -> np.ndarray:
    """Training people EASE never sees; settings and probabilities are fitted on them."""
    sizes = train.groupby("user_id").size()
    return np.random.default_rng(HOLDOUT_SEED).choice(sizes.index[sizes >= HOLDOUT_MIN], HOLDOUT_USERS, replace=False)


def film_means(train: pd.DataFrame, films) -> np.ndarray:
    rows = films.rows(train.movie_id)
    count = np.bincount(rows, minlength=len(films.index))
    return (np.bincount(rows, train.rating, minlength=len(films.index)) + 20 * train.rating.mean()) / (count + 20)


def encode(ratings: pd.DataFrame, films, kind: str, means: np.ndarray) -> tuple[pd.Index, sparse.csr_matrix]:
    """People as rows, films as columns. A film that was not rated is always 0."""
    who, index = pd.factorize(ratings.user_id, sort=True)
    rows = films.rows(ratings.movie_id)
    rating = ratings.rating.to_numpy(float)
    if kind == "likes":
        value = (rating >= ev.LIKED).astype(float)
    else:
        base = np.full(len(rating), 3.5) if kind == "signed" else means[rows]
        n = np.bincount(who)
        # A person's own level is pulled towards the average, since ten answers say little about it.
        level = np.bincount(who, rating - base) / (n + 5)
        if kind == "tapped":
            level[:] = 0  # someone who only taps loved films has not shown a level; taking it off would erase the love
        value = rating - base - level[who]
    return pd.Index(index), sparse.csr_matrix((value.astype(np.float32), (who, rows)), shape=(len(index), len(films.index)))


def gram(x: sparse.csr_matrix) -> np.ndarray:
    """X'X, upper triangle only. Dense blocks let the CPU's matrix unit do the work."""
    g = np.zeros((x.shape[1], x.shape[1]), np.float32, order="F")
    for start in range(0, x.shape[0], BLOCK):
        g = blas.ssyrk(1.0, x[start:start + BLOCK].toarray(order="F"), beta=1.0, c=g, trans=1, overwrite_c=1)
    return g


def solve(g: np.ndarray, ridge: float, dropout: float = 0.0) -> np.ndarray:
    """Film-to-film weights: column j holds what each film says about film j."""
    p = g.copy(order="F")
    diagonal = np.diag_indices_from(p)
    # Randomly hiding a share of the training ratings has this exact closed form (Steck 2020).
    p[diagonal] += ridge + dropout / (1 - dropout) * p[diagonal]
    p, failed = lapack.spotrf(p, overwrite_a=1)
    if failed:
        raise np.linalg.LinAlgError("matrix is not positive definite; raise the ridge")
    p, failed = lapack.spotri(p, overwrite_c=1)
    if failed:
        raise np.linalg.LinAlgError("inversion failed")
    # From here everything happens in place: with 19,000 films each extra copy costs 1.5 GB.
    for start in range(0, len(p), BLOCK):
        stop = min(start + BLOCK, len(p))
        p[stop:, start:stop] = p[start:stop, stop:].T
        block = np.triu(p[start:stop, start:stop])
        p[start:stop, start:stop] = block + np.triu(block, 1).T
    p /= -p.diagonal().copy()
    p[diagonal] = 0
    return p


def score(x: sparse.csr_matrix, weights: np.ndarray, people: np.ndarray, columns: np.ndarray) -> np.ndarray:
    """Score chosen (person, film) rows without holding every person's full list in memory."""
    result = np.zeros(len(people), np.float32)
    order = np.argsort(people, kind="stable")
    for start in range(0, x.shape[0], BLOCK):
        lo, hi = np.searchsorted(people[order], [start, start + BLOCK])
        part = order[lo:hi]
        full = x[start:start + BLOCK] @ weights
        result[part] = full[people[part] - start, columns[part]]
    return result
