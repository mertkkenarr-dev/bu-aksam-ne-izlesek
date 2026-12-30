"""A second film is only offered to people who showed that they know the first. The list is in labels/sequels.csv:
Wikidata's order also links Shrek to Chicken Run, because the same studio made them one after the other."""

import numpy as np
import pandas as pd

import evaluate as ev

LIST = ev.ROOT / "labels" / "sequels.csv"


class Sequels:
    def __init__(self, index: pd.Index):
        table = pd.read_csv(LIST)
        needs = dict(zip(index.get_indexer(table.movie_id), index.get_indexer(table.needs)))
        self.first, self.place = np.arange(len(index)), np.zeros(len(index), int)
        for film in needs:
            step, at = 0, film
            while at in needs:
                step, at = step + 1, needs[at]
            self.first[film], self.place[film] = at, step

    def too_early(self, answered: list[np.ndarray]) -> np.ndarray:
        """Films some person cannot start with. Knowing part three is enough for part two."""
        blocked = np.zeros(len(self.first), bool)
        for films in answered:
            known = np.full(len(self.first), -1)
            np.maximum.at(known, self.first[films], self.place[films])
            blocked |= (self.place > 0) & (known[self.first] < self.place - 1)
        return blocked
