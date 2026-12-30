"""Stage 4: judge EASE on the tuning people against the simple methods. Usage: run_ease.py [n_answers]"""

import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

import baselines as bl
import ease
import evaluate as ev
from run_baselines import table
from train_ease import KIND, OUT

COLUMNS = {"tags": ["quality", "leniency", "tags"], "ease": ["quality", "leniency", "ease"],
           "ease+tags": ["quality", "leniency", "tags", "ease"]}


class EaseTaste:
    """Probability that one person likes one film, fitted on people EASE was not trained on."""

    def __init__(self, train: pd.DataFrame, films, n_answers: int, columns: dict[str, list[str]] = COLUMNS):
        self.films, self.columns = films, columns
        self.weights = np.load(OUT / "ease_weights.npy", mmap_mode="r")
        self.means = np.load(OUT / "ease_film_means.npy")
        held = ease.holdout_users(train)
        some = train[train.user_id.isin(held)].copy()
        some["key"] = np.random.default_rng(1).random(len(some))
        some = some.sort_values(["user_id", "key"])
        position = some.groupby("user_id").cumcount()
        # Everyone in the holdout has 30+ ratings, so ten are always left to predict.
        shown, target = some[position < n_answers], some[(position >= n_answers) & (position < n_answers + 20)]
        liked = (target.rating >= ev.LIKED).to_numpy()
        self.scale = 1.0
        # Subtracting only a person's own rating from the like rate would spell out the answer (audit, 30 December).
        # So the mix is fitted on film facts these people had no part in; visitors get the facts from everybody.
        self.films = bl.load_films(train, films.tags_before, without=held)
        features = self.features(shown, target.user_id, target.movie_id)
        self.films = films
        self.scale = features.ease.std()
        features["ease"] /= self.scale
        self.models = {name: LogisticRegression(alpha=0.01, max_iter=500).fit(features[c].to_numpy(), liked)
                       for name, c in columns.items()}

    def features(self, answers, user_ids, movie_ids, own_like=0.0, own_count=0.0, share: float = 1.0) -> pd.DataFrame:
        result = bl.features(bl.describe(answers, self.films), self.films, user_ids, movie_ids, own_like, own_count)
        index, x = ease.encode(answers, self.films, KIND, self.means)
        raw = ease.score(x, self.weights, index.get_indexer(user_ids), self.films.rows(movie_ids))
        return result.assign(ease=raw * share / self.scale)

    def probability(self, name: str, features: pd.DataFrame) -> np.ndarray:
        return self.models[name].predict_proba(features[self.columns[name]].to_numpy())[:, 1]


def pair_scores(cases, answers, taste: EaseTaste) -> dict[str, np.ndarray]:
    a, b = (taste.features(answers, cases[c], cases.movie_id) for c in ("user_a", "user_b"))
    # Two people's answers add up to twice the signal of one, so the pooled score is halved.
    both = taste.features(bl.pooled(answers, cases), cases.case, cases.movie_id, share=0.5)
    scores = {"most liked": a.quality.to_numpy(), "midpoint, plain": (a.tags + b.tags).to_numpy(),
              "ease only: sum": (a.ease + b.ease).to_numpy(),
              "ease+tags: midpoint, fair": taste.probability("ease+tags", both)}
    for name in COLUMNS:
        pa, pb = taste.probability(name, a), taste.probability(name, b)
        rules = bl.RULES if name == "ease+tags" else {"product": bl.RULES["product"]}
        scores |= {f"{name}: {rule}": combine(pa, pb) for rule, combine in rules.items()}
    return scores


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else ev.MAIN_ANSWERS
    train = pd.read_parquet(ev.SPLIT / "train.parquet")
    films = bl.load_films(train)
    taste = EaseTaste(train, films, n)
    del train
    answers = ev.load_answers("tune", n)
    pd.set_option("display.width", 200)

    pairs = ev.load("tune", "pairs")
    scores = pair_scores(pairs.drop(columns=["rating_a", "rating_b"]), answers, taste)
    result = [table(pairs, scores, "most liked").assign(table="pairs", answers=n)]
    print(f"\npairs, {n} answers\n{result[0].drop(columns=['table', 'answers']).round(3).to_string(index=False)}")
    main_pick = ev.recommend(pairs, lambda _: scores["ease+tags: product"])
    for name in ("midpoint, plain", "ease+tags: midpoint, fair", "tags: product", "most liked"):
        gain = ev.gain(main_pick, ev.recommend(pairs, lambda _, s=scores[name]: s))
        print(f"ease+tags: product minus {name}: {gain[0]:+.3f} ({gain[1]:+.3f} to {gain[2]:+.3f})  passes={ev.passes(gain)}", flush=True)

    solo = ev.load("tune", "solo")
    a = taste.features(answers, solo.user_a, solo.movie_id)
    scores = {"most liked": a.quality.to_numpy(), **{name: taste.probability(name, a) for name in COLUMNS}}
    result.append(table(solo, scores, "most liked").assign(table="solo", answers=n))
    print(f"\nsolo, {n} answers\n{result[1].drop(columns=['table', 'answers']).round(3).to_string(index=False)}")
    pd.concat(result).to_parquet(ev.P / "results" / f"04_ease_{n}.parquet", index=False)


if __name__ == "__main__":
    main()
