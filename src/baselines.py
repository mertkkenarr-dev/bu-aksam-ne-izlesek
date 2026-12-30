"""Simple recommenders: film quality plus similarity to what a person liked. No learning from other people's taste."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import LogisticRegression

import evaluate as ev

MIN_TAG_USES = 50
PRIOR = 50               # ratings' worth of "average film" mixed into every like rate
N_FIT_USERS = 20_000
TARGETS_PER_USER = 20
FIT_SEED = 3
FEATURES = {"quality": ["quality", "leniency"], "genres": ["quality", "leniency", "genres"],
            "tags": ["quality", "leniency", "tags"], "genres+tags": ["quality", "leniency", "genres", "tags"],
            "new film": ["leniency", "genres"]}


def logit(p):
    return np.log(p / (1 - p))


def unit_rows(matrix: sparse.csr_matrix) -> sparse.csr_matrix:
    length = np.sqrt(np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel())
    return sparse.diags(1 / np.where(length > 0, length, 1)).dot(matrix).tocsr().astype(np.float32)


def weighted_unit(rows, columns, counts, n_rows: int) -> sparse.csr_matrix:
    """TF-IDF: a label shared by few films says more about a film than a label shared by thousands."""
    matrix = sparse.csr_matrix((np.log1p(counts), (rows, columns)), shape=(n_rows, columns.max() + 1))
    idf = np.log(n_rows / np.bincount(matrix.indices, minlength=matrix.shape[1]).clip(1))
    return unit_rows(matrix.dot(sparse.diags(idf)))


@dataclass
class Films:
    index: pd.Index                      # movie_id -> row
    liked: np.ndarray
    rated: np.ndarray
    overall: float
    vectors: dict[str, sparse.csr_matrix]
    tags_before: str | None = None

    def rows(self, movie_ids) -> np.ndarray:
        rows = self.index.get_indexer(movie_ids)
        if (rows < 0).any():
            raise KeyError("unknown film")
        return rows

    def quality(self, rows, own_like=0.0, own_count=0.0) -> np.ndarray:
        """Log-odds that an average person likes the film, optionally without one person's own rating."""
        return logit((self.liked[rows] - own_like + PRIOR * self.overall) / (self.rated[rows] - own_count + PRIOR))


def load_films(train: pd.DataFrame, tags_before: str | None = None, without=()) -> Films:
    """without: people whose ratings and tags must leave no trace in what we know about the films."""
    train = train[~train.user_id.isin(without)]
    films = pd.read_parquet(ev.SPLIT / "films.parquet").sort_values("movie_id")
    index = pd.Index(films.movie_id)
    rows = index.get_indexer(train.movie_id)
    liked = np.bincount(rows, train.rating >= ev.LIKED, minlength=len(index))
    rated = np.bincount(rows, minlength=len(index)).astype(float)

    genres = pd.read_parquet(ev.P / "movies.parquet", columns=["movie_id", "genres"]).explode("genres").dropna()
    genres = genres[genres.movie_id.isin(index)]
    vectors = {"genres": weighted_unit(index.get_indexer(genres.movie_id), pd.factorize(genres.genres)[0],
                                       np.ones(len(genres)), len(index))}

    tags = pd.read_parquet(ev.P / "tags.parquet", columns=["user_id", "movie_id", "tag", "tagged_at"])
    if tags_before:
        tags = tags[tags.tagged_at < tags_before]
    tags = tags.drop(columns="tagged_at")
    tags = tags[~tags.user_id.isin(without)]
    # Judged people's tags would reveal which hidden films they saw; "new" films must look untagged.
    tags = tags[(tags.user_id % 10 > 1) & tags.movie_id.isin(films.movie_id[~films.is_new])]
    tags["tag"] = tags.tag.str.strip().str.lower()
    tags = tags.drop_duplicates()
    counts = tags.groupby(["movie_id", "tag"]).size().rename("n").reset_index()
    counts = counts[counts.groupby("tag").n.transform("sum") >= MIN_TAG_USES]
    vectors["tags"] = weighted_unit(index.get_indexer(counts.movie_id), pd.factorize(counts.tag)[0],
                                    counts.n.to_numpy(float), len(index))
    return Films(index, liked, rated, liked.sum() / rated.sum(), vectors, tags_before)


@dataclass
class People:
    index: pd.Index
    leniency: np.ndarray                 # log-odds that this person likes a film, from their answers
    profiles: dict[str, sparse.csr_matrix]


def describe(answers: pd.DataFrame, films: Films) -> People:
    """Turn each person's answers into a taste profile: liked films pull, disliked films push away."""
    who, index = pd.factorize(answers.user_id, sort=True)
    n = np.bincount(who)
    mean = (np.bincount(who, answers.rating) + 5 * 3.5) / (n + 5)
    likes = np.bincount(who, answers.rating >= ev.LIKED)
    weights = sparse.csr_matrix((answers.rating - mean[who], (who, films.rows(answers.movie_id))),
                                shape=(len(index), len(films.index)))
    return People(pd.Index(index), logit((likes + 2 * films.overall) / (n + 2)),
                  {name: unit_rows(weights.dot(v)) for name, v in films.vectors.items()})


def similarity(profile: sparse.csr_matrix, vectors: sparse.csr_matrix, people, rows, chunk: int = 200_000) -> np.ndarray:
    parts = [np.asarray(profile[people[i:i + chunk]].multiply(vectors[rows[i:i + chunk]]).sum(axis=1)).ravel()
             for i in range(0, len(rows), chunk)]
    return np.concatenate(parts)


def features(people: People, films: Films, user_ids, movie_ids, own_like=0.0, own_count=0.0) -> pd.DataFrame:
    who, rows = people.index.get_indexer(user_ids), films.rows(movie_ids)
    if (who < 0).any():
        raise KeyError("person without answers")
    table = {"quality": films.quality(rows, own_like, own_count), "leniency": people.leniency[who]}
    return pd.DataFrame(table | {name: similarity(people.profiles[name], v, who, rows) for name, v in films.vectors.items()})


def practice_cases(train: pd.DataFrame, n_answers: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replay the visitor situation on training people: a few answers shown, other ratings to predict."""
    rng = np.random.default_rng(FIT_SEED)
    sizes = train.groupby("user_id").size()
    users = rng.choice(sizes.index[sizes >= n_answers + 10], N_FIT_USERS, replace=False)
    some = train[train.user_id.isin(users)].copy()
    some["key"] = rng.random(len(some))
    some = some.sort_values(["user_id", "key"])
    position = some.groupby("user_id").cumcount()
    return some[position < n_answers], some[(position >= n_answers) & (position < n_answers + TARGETS_PER_USER)]


class Taste:
    """Probability that one person likes one film."""

    def __init__(self, train: pd.DataFrame, films: Films, n_answers: int):
        shown, target = practice_cases(train, n_answers)
        liked = (target.rating >= ev.LIKED).to_numpy()
        table = features(describe(shown, films), films, target.user_id, target.movie_id, liked, 1.0)
        self.films = films
        self.models = {name: LogisticRegression(alpha=0.01, max_iter=500).fit(table[columns].to_numpy(), liked)
                       for name, columns in FEATURES.items()}

    def probability(self, name: str, table: pd.DataFrame) -> np.ndarray:
        return self.models[name].predict_proba(table[FEATURES[name]].to_numpy())[:, 1]


def pooled(answers: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """Treat two people as one: all their answers under the pair's case number."""
    members = pairs.drop_duplicates("case").melt("case", ["user_a", "user_b"], value_name="user_id")
    return members.merge(answers, on="user_id")[["case", "movie_id", "rating"]].rename(columns={"case": "user_id"})


RULES = {"product": lambda a, b: a * b, "mean": lambda a, b: a + b, "least misery": np.minimum}
