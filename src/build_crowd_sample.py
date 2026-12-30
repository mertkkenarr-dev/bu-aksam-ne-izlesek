"""Keep how much 3,000 held-out people and pairs would like every film on offer; crowd.py learns its prices from this."""

import numpy as np
import pandas as pd

from check_variety import cases_of
from crowd import SAMPLE
from page_answers import visitors
from recommend import Recommender
from variety_rules import joint, like_odds

N_CASES = 3_000


def main() -> None:
    maker = Recommender(page=True)
    answers = visitors("holdout", pd.Series(maker.films.rated, maker.films.index), 2 * N_CASES)
    rows = np.flatnonzero(maker.on_offer(since=0))
    index, odds = like_odds(maker, answers, rows)
    parts = {table: joint(odds, cases_of("holdout", table, len(index))[:N_CASES]).astype(np.float16) for table in ("solo", "pairs")}
    np.savez(SAMPLE, rows=rows, **parts)
    print({k: v.shape for k, v in parts.items()}, f"{SAMPLE.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
