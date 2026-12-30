"""Mood and content labels of the films on offer, from the repository into data/processed.

own: written for this project. viewers: at least three MovieLens viewers wrote a matching tag. Either one is enough.
"""

import pandas as pd

import evaluate as ev

FILE = ev.ROOT / "labels" / "film_labels.csv"


def main() -> None:
    table = pd.read_csv(FILE)
    table.to_parquet(ev.P / "labels.parquet", index=False)
    print(table.movie_id.nunique(), "films")


if __name__ == "__main__":
    main()
