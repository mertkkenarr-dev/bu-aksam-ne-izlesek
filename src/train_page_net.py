"""Train the taste network on answers in the page's form. Usage: train_page_net.py [seed]"""

import sys

import pandas as pd

import baselines as bl
import ease
import evaluate as ev
import tastenet as tn
from train_ease import OUT
from train_tastenet import fit


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
    films = bl.load_films(train)
    learners = train[~train.user_id.isin(ease.holdout_users(train))]
    del train
    net = fit(learners, films, 0, 128, 0.1, 12_000, seed, lambda _, step, loss: print(step, round(loss, 4), flush=True), tn.PageBatches)
    tn.save(net, OUT / f"tastenet_page_s{seed}.pt")
    print("done", flush=True)


if __name__ == "__main__":
    main()
