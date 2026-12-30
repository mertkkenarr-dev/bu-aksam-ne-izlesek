"""Stage 7: EASE against the taste network on the tuning people. Usage: run_tastenet.py model_name n_answers"""

import sys

import numpy as np
import pandas as pd

import baselines as bl
import evaluate as ev
import tastenet as tn
from run_ease import EaseTaste
from train_ease import OUT

OLD = ["quality", "leniency", "tags", "ease"]
COLUMNS = {"ease+tags": OLD, "net": ["net"], "ease+tags+net": [*OLD, "net"]}


class NetTaste(EaseTaste):
    """The old model with the network's opinion as one more input."""

    def __init__(self, train, films, n_answers: int, net: tn.TasteNet):
        self.net = net
        super().__init__(train, films, n_answers, COLUMNS)

    def features(self, answers, user_ids, movie_ids, own_like=0.0, own_count=0.0, share: float = 1.0) -> pd.DataFrame:
        old = super().features(answers, user_ids, movie_ids, own_like, own_count, share)
        return old.assign(net=tn.score(self.net, answers, self.films, user_ids, movie_ids))


def line(name: str, pick: pd.DataFrame, against: dict[str, pd.DataFrame]) -> dict:
    row = {"version": name, "success": pick.success.mean(), "bad": pick.bad.mean()} | ev.diversity(pick.movie_id)
    for label, other in against.items():
        row[f"vs {label}"], row[f"low {label}"], row[f"high {label}"] = ev.gain(pick, other)
    return row


def main() -> None:
    name, n = sys.argv[1], int(sys.argv[2])
    train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
    films = bl.load_films(train)
    taste = NetTaste(train, films, n, tn.load(OUT / f"tastenet_{name}.pt"))
    del train
    answers, results = ev.load_answers("tune", n), []
    for table in ("pairs", "solo"):
        cases = ev.load("tune", table)
        parts = [taste.features(answers, cases[c], cases.movie_id) for c in ("user_a", "user_b") if c in cases]
        scores = {"most liked": parts[0].quality.to_numpy()} | {v: np.prod([taste.probability(v, p) for p in parts], axis=0) for v in COLUMNS}
        if table == "pairs":
            both = taste.features(bl.pooled(answers, cases), cases.case, cases.movie_id, share=0.5)
            scores["ease+tags+net, fair midpoint"] = taste.probability("ease+tags+net", both)
        picks = {k: ev.recommend(cases, lambda _, s=s: s) for k, s in scores.items()}
        against = {"most liked": picks["most liked"], "ease+tags": picks["ease+tags"]}
        if table == "pairs":
            against["midpoint"] = picks["ease+tags+net, fair midpoint"]
        result = pd.DataFrame([line(k, p, against) for k, p in picks.items()]).assign(table=table, answers=n, model=name)
        results.append(result)
        print(f"\n{table}, {name}, {n} answers\n{(result.set_index('version').drop(columns=['table', 'answers', 'model'])).round(3).T.to_string()}", flush=True)
    pd.concat(results).to_parquet(ev.P / "results" / f"07_{name}_{n}.parquet", index=False)


if __name__ == "__main__":
    main()
