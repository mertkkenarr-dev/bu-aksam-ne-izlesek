"""Every filter has its own crowd favourite, so its price is learned on the spot from people kept out of training."""

import numpy as np

from train_ease import OUT

SAMPLE = OUT / "crowd_sample_page.npz"  # made by build_crowd_sample.py
STAR_SAMPLE = OUT / "crowd_sample.npz"  # for the older model, which hears star ratings
CAP, CONTENDERS, ROUNDS = 0.09, 30, 200
# Within one mood the favourite is often truly the best film. A higher price made room for clearly worse ones:
# "happy ending" lost most of its lead over the most liked film.
MAX_PRICE = 0.2


def crowd_prices(score: np.ndarray, cap: float, rounds: int = 400) -> np.ndarray:
    """Raise a film's price while it wins more than its share, lower it while it wins less."""
    price = np.zeros(score.shape[1], np.float32)
    for i in range(rounds):
        share = np.bincount((score - price).argmax(1), minlength=len(price)) / len(score)
        step = 2.0 * (1 - i / rounds) + 0.05
        price = np.maximum(0, price + step * np.clip(share - 0.9 * cap, -cap, None))
    return price


class Crowd:
    def __init__(self, sample=SAMPLE):
        saved = np.load(sample)
        self.rows, self.scores = saved["rows"], {1: saved["solo"], 2: saved["pairs"]}
        self.memory: dict[tuple, np.ndarray] = {}

    def price(self, possible: np.ndarray, cost: np.ndarray, n_people: int) -> np.ndarray:
        """One price per film of the catalogue. With few films left the cap must be looser: ten films cannot all stay under 5%."""
        key = (n_people, possible.tobytes(), cost.tobytes())
        if key not in self.memory:
            if len(self.memory) > 200:
                self.memory.clear()
            columns = np.flatnonzero(possible[self.rows])
            result = np.zeros(len(possible))
            if len(columns) > 1:
                score = self.scores[n_people][:, columns].astype(np.float32) - cost[self.rows[columns]].astype(np.float32)
                if len(columns) > CONTENDERS:
                    near = np.unique(np.argpartition(-score, CONTENDERS, axis=1)[:, :CONTENDERS])
                    score, columns = score[:, near], columns[near]
                result[self.rows[columns]] = np.minimum(crowd_prices(score, max(CAP, 3 / possible.sum()), ROUNDS), MAX_PRICE)
            self.memory[key] = result
        return self.memory[key]
