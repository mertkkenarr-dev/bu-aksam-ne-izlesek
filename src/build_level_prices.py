"""What the favourites of each level pay, so that no film wins a place for more than about 3% of the people (2% when all films compete). Learned on held-out training people."""

import numpy as np
import pandas as pd

from crowd import SAMPLE, crowd_prices
from recommend import ANY_LEVEL, LEVEL_PRICES, SINCE_CHOICES, Recommender

CAP, ANY_CAP, CONTENDERS = 0.03, 0.02, 40


def main() -> None:
    maker, saved = Recommender(page=True), np.load(SAMPLE)
    rows, result = saved["rows"], []
    for n_people, table in ((1, "solo"), (2, "pairs")):
        scores = saved[table]
        for since in SINCE_CHOICES:
            possible = maker.on_offer(False, since)
            for level, inside in [*enumerate(maker.levels(possible)), (ANY_LEVEL, possible)]:
                if not inside.any():
                    continue
                columns = np.flatnonzero(inside[rows])
                score = scores[:, columns].astype(np.float32)
                near = np.unique(np.argpartition(-score, min(CONTENDERS, len(columns) - 1), axis=1)[:, :CONTENDERS])
                price = crowd_prices(score[:, near], max(ANY_CAP if level == ANY_LEVEL else CAP, 3 / len(columns)))
                paid = np.flatnonzero(price > 0.001)
                result.append(pd.DataFrame({"n_people": n_people, "since": since, "level": level, "movie_id": maker.films.index[rows[columns[near[paid]]]], "price": price[paid]}))
                share = np.bincount((score[:, near] - price).argmax(1)).max() / len(score)
                print(f"{n_people} people, since {since}, level {level}: {len(columns)} films, most frequent {share:.1%}", flush=True)
    pd.concat(result).to_parquet(LEVEL_PRICES, index=False)


if __name__ == "__main__":
    main()
