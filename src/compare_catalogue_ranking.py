"""The fixed test only ranks films a person chose to watch. This check ranks the WHOLE catalogue.

People rate films they expected to like, so a film with 150 devoted viewers looks wonderful for everybody.
hit: share of the top 20 that the person really watched and liked (among ratings never shown to a model).
liked if watched: of the top-20 films they did watch, the share they liked.
Usage: compare_catalogue_ranking.py holdout|tune n_people
"""

import sys

import numpy as np
import pandas as pd

import baselines as bl
import ease
import evaluate as ev
import tastenet as tn
from recommend import DEFAULT_SINCE, MODEL, Recommender
from run_tastenet import COLUMNS

K = 20


def people_and_hidden(group: str, n_people: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ten answers per person, and everything else they rated."""
    if group == "tune":
        answers, hidden = ev.load_answers("tune"), ev.load("tune", "solo").rename(columns={"user_a": "user_id", "rating_a": "rating"})
        users = np.random.default_rng(0).choice(hidden.user_id.unique(), n_people, replace=False)
        return answers[answers.user_id.isin(users)], hidden[hidden.user_id.isin(users)]
    train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
    users = np.random.default_rng(0).choice(np.sort(ease.holdout_users(train)), n_people, replace=False)
    some = train[train.user_id.isin(users)].copy()
    some["key"] = np.random.default_rng(1).random(len(some))
    some = some.sort_values(["user_id", "key"])
    first = some.groupby("user_id").cumcount() < ev.MAIN_ANSWERS
    return some[first], some[~first]


def main() -> None:
    maker = Recommender()
    films, taste = maker.films, maker.taste
    answers, hidden = people_and_hidden(sys.argv[1], int(sys.argv[2]))
    offer = np.flatnonzero(maker.worth_offering & (maker.year >= DEFAULT_SINCE))
    rated = films.rated[offer]
    people = bl.describe(answers, films)
    index, x = ease.encode(answers, films, "residual", taste.means)
    parts = {"quality": np.broadcast_to(maker.quality[offer], (len(index), len(offer))),
             "tags": (people.profiles["tags"] @ films.vectors["tags"][offer].T).toarray(),
             "ease": (x @ taste.weights)[:, offer] / taste.scale, "net": tn.score_all(taste.net, answers, films)[:, offer]}

    def mix(model: str, net=None) -> np.ndarray:
        weight = dict(zip(COLUMNS[model], taste.models[model].coef_[0]))
        return sum(w * (net if c == "net" and net is not None else parts[c]) for c, w in weight.items() if c != "leniency")

    truth = np.zeros((len(index), len(films.index)), np.int8)  # 0 not watched, 1 watched, 2 liked
    truth[index.get_indexer(hidden.user_id), films.rows(hidden.movie_id)] = 1 + (hidden.rating >= ev.LIKED)
    truth = truth[:, offer]
    shown = np.zeros((len(index), len(films.index)), bool)
    shown[index.get_indexer(answers.user_id), films.rows(answers.movie_id)] = True
    shown = shown[:, offer]

    full, net = mix(MODEL), parts["net"]
    versions = {"most liked": parts["quality"], "ease+tags": mix("ease+tags"), "with network": full}
    versions |= {f"network, doubt {c}": full - c / np.sqrt(rated) for c in (5, 10, 20, 40)}
    versions |= {f"network, fame {a}": full + a * np.log(rated) for a in (0.1, 0.2, 0.4, 0.8)}
    middle = net.mean(1, keepdims=True)
    versions |= {f"network, shrink {k}": mix(MODEL, middle + (net - middle) * rated / (rated + k)) for k in (500, 3000)}
    rows = []
    for name, score in versions.items():
        top = np.argsort(-np.where(shown, -np.inf, score), axis=1)[:, :K]
        seen = np.take_along_axis(truth, top, 1)
        first = pd.Series(top[:, 0]).value_counts(normalize=True)
        rows.append({"version": name, "hit": (seen == 2).mean(), "liked if watched": (seen == 2).sum() / max((seen > 0).sum(), 1),
                     "middle film's ratings": int(np.median(rated[top])), "different in top 20": len(np.unique(top)),
                     "same first film": first.iloc[0]})
    pd.set_option("display.width", 200)
    print(f"{sys.argv[1]}: {len(index)} people, {len(offer)} films\n" + pd.DataFrame(rows).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
