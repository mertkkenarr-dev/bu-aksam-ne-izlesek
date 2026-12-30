"""Train the chosen EASE model once and save it. Settings were chosen on held-out training people."""

import numpy as np
import pandas as pd

import baselines as bl
import ease
import evaluate as ev

RIDGE, DROPOUT, KIND = 1000, 0.99, "residual"
OUT = ev.P / "models"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    train = pd.read_parquet(ev.SPLIT / "train.parquet")
    films = bl.load_films(train)
    held = train.user_id.isin(ease.holdout_users(train))
    means = ease.film_means(train[~held], films)
    x = ease.encode(train[~held], films, KIND, means)[1]
    del train, held
    np.save(OUT / "ease_weights.npy", ease.solve(ease.gram(x), RIDGE, DROPOUT))
    np.save(OUT / "ease_film_means.npy", means)


if __name__ == "__main__":
    main()
