"""The model behind the page: like NetTaste, but every part is fitted on answers in the page's form."""

import pickle

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

import baselines as bl
import ease
import evaluate as ev
import page_answers as pa
import tastenet as tn
from run_tastenet import NetTaste
from train_ease import OUT

NET, MODEL = "page_s0", "page"
BUNDLE = OUT / f"taste_{NET}.pkl"


class PageTaste(NetTaste):
    kind = "tapped"

    def __init__(self, train: pd.DataFrame, films, net: tn.TasteNet):
        self.net, self.scale = net, 1.0
        # How many films somebody loved is left out: on the page it only says how long they kept tapping.
        # EASE and film quality are left out too: without them nothing measurable is lost, and the rest fits on a phone.
        self.columns = {MODEL: ["tags", "net"]}
        self.weights = np.load(OUT / "ease_weights.npy", mmap_mode="r")
        self.means = np.load(OUT / "ease_film_means.npy")
        shown, target = pa.practice(train)
        self.films = bl.load_films(train, films.tags_before, without=ease.holdout_users(train))
        table = self.features(shown, target.user_id, target.movie_id)
        self.scale = table.ease.std()
        table["ease"] /= self.scale
        self.films = films
        self.models = {MODEL: LogisticRegression(alpha=0.01, max_iter=500).fit(table[self.columns[MODEL]].to_numpy(), target.rating >= ev.LIKED)}

    def features(self, answers, user_ids, movie_ids) -> pd.DataFrame:
        table = bl.features(bl.describe(answers, self.films), self.films, user_ids, movie_ids)
        index, x = ease.encode(answers, self.films, self.kind, self.means)
        raw = ease.score(x, self.weights, index.get_indexer(user_ids), self.films.rows(movie_ids))
        return table.assign(ease=raw / self.scale, net=tn.score(self.net, answers, self.films, user_ids, movie_ids))


def load() -> PageTaste:
    if BUNDLE.exists():
        taste = pickle.loads(BUNDLE.read_bytes())
    else:
        train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
        taste = PageTaste(train, bl.load_films(train), tn.load(OUT / f"tastenet_{NET}.pt"))
        taste.weights = None
        BUNDLE.write_bytes(pickle.dumps(taste))
    taste.weights = np.load(OUT / "ease_weights.npy", mmap_mode="r")
    return taste
