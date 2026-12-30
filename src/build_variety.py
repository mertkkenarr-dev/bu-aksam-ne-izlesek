"""Learn how much each crowd favourite must pay, for every setting of the page. Learned on held-out training people."""

import numpy as np
import pandas as pd

from check_variety import cases_of
from page_answers import visitors
from recommend import PRICES, SINCE_CHOICES, Recommender
from variety_rules import N_PEOPLE, crowd_prices, joint, like_odds

CAP = 0.045  # slightly under the promised 5%, because new visitors differ from the people it is learned on
CONTENDERS = 40


def main() -> None:
    maker = Recommender(page=True)
    answers = visitors("holdout", pd.Series(maker.films.rated, maker.films.index), N_PEOPLE)
    widest = np.flatnonzero(maker.on_offer(since=0))
    index, odds = like_odds(maker, answers, widest)
    result = []
    for n_people in (1, 2):
        score = joint(odds, cases_of("holdout", "pairs" if n_people == 2 else "solo", len(index)))
        for explore in (False, True):
            for since in SINCE_CHOICES:
                offered = np.flatnonzero(maker.on_offer(explore, since)[widest])
                part = score[:, offered]
                # Only films near the top for somebody can ever win; leaving out the rest makes this ten times faster.
                near = np.unique(np.argpartition(-part, CONTENDERS, axis=1)[:, :CONTENDERS])
                price = np.zeros(len(offered), np.float32)
                price[near] = crowd_prices(part[:, near], CAP)
                share = np.bincount((part - price).argmax(1)).max() / len(part)
                before = np.bincount(part.argmax(1)).max() / len(part)
                paid = np.flatnonzero(price > 0.001)
                print(f"{n_people} people, explore {explore}, since {since}: most frequent {before:.1%} -> {share:.1%}, {len(paid)} films pay", flush=True)
                result.append(pd.DataFrame({"n_people": n_people, "explore": explore, "since": since,
                                            "movie_id": maker.films.index[widest[offered[paid]]], "price": price[paid]}))
    pd.concat(result).to_parquet(PRICES, index=False)


if __name__ == "__main__":
    main()
