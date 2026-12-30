"""Three ways to stop one film from being everybody's recommendation. Tuned on held-out training people, confirmed on tuning people.

Usage: variety_rules.py
"""

import numpy as np
import pandas as pd

import baselines as bl
import evaluate as ev
from compare_catalogue_ranking import people_and_hidden
from crowd import crowd_prices
from recommend import DEFAULT_SINCE, Recommender

N_PEOPLE, N_PAIRS = 6_000, 12_000


def like_odds(maker: Recommender, answers: pd.DataFrame, offer: np.ndarray, chunk: int = 1_000) -> tuple[pd.Index, np.ndarray]:
    """Log-odds per person and offered film; films already answered are out."""
    users, parts = np.sort(answers.user_id.unique()), []
    for i in range(0, len(users), chunk):
        some = answers[answers.user_id.isin(users[i:i + chunk])]
        index, chance = maker.probabilities(some)
        odds = bl.logit(np.clip(chance, 1e-6, 1 - 1e-6)).astype(np.float32)
        odds[index.get_indexer(some.user_id), maker.films.rows(some.movie_id)] = -20
        parts.append(odds[:, offer])
    return pd.Index(users), np.concatenate(parts)


def joint(odds: np.ndarray, people: np.ndarray) -> np.ndarray:
    """Log chance that everybody in the row likes the film. people: one row per case."""
    return sum(-np.logaddexp(0, -odds[p]) for p in people.T)


def judge(name: str, top: np.ndarray, plain: np.ndarray, truth: np.ndarray, people: np.ndarray) -> dict:
    rows = np.arange(len(top))
    share = np.sort(np.bincount(top, minlength=plain.shape[1]) / len(top))[::-1]
    watched = (truth[people, top[:, None]] > 0).all(1)
    liked = (truth[people, top[:, None]] == 2).all(1)
    return {"rule": name, "most frequent": share[0], "top 10 films": share[:10].sum(), "different": (share > 0).sum(),
            "model's own chance": np.exp(plain[rows, top]).mean(), "watched by all": watched.sum(), "liked if watched": liked.sum() / max(watched.sum(), 1)}


def main() -> None:
    maker = Recommender()
    offer = np.flatnonzero(maker.worth_offering & (maker.year >= DEFAULT_SINCE))
    data = {}
    for group in ("holdout", "tune"):
        answers, hidden = people_and_hidden(group, N_PEOPLE)
        index, odds = like_odds(maker, answers, offer)
        truth = np.zeros((len(index), len(maker.films.index)), np.int8)
        truth[index.get_indexer(hidden.user_id), maker.films.rows(hidden.movie_id)] = 1 + (hidden.rating >= ev.LIKED)
        rng = np.random.default_rng(4)
        pairs = np.stack([rng.permutation(len(index)) for _ in range(4)]).reshape(2, -1).T[:N_PAIRS]
        data[group] = odds, truth[:, offer], pairs[pairs[:, 0] != pairs[:, 1]]
    odds, truth, pairs = data["holdout"]
    learn = joint(odds, pairs)
    average = odds.clip(-8).mean(0)
    prices = {cap: crowd_prices(learn, cap) for cap in (0.10, 0.05, 0.03, 0.02)}
    pd.set_option("display.width", 220)
    for group, (odds, truth, pairs) in data.items():
        plain, rows = joint(odds, pairs), []
        rows.append(judge("none", plain.argmax(1), plain, truth, pairs))
        for part in (0.25, 0.5, 0.75):
            rows.append(judge(f"personal difference {part}", joint(odds - part * average, pairs).argmax(1), plain, truth, pairs))
        luck = np.random.default_rng(9).gumbel(size=plain.shape).astype(np.float32)
        for heat in (0.05, 0.1, 0.2):
            rows.append(judge(f"draw among close {heat}", (plain + heat * luck).argmax(1), plain, truth, pairs))
        del luck
        for cap, price in prices.items():
            rows.append(judge(f"crowd price {cap:.0%}", (plain - price).argmax(1), plain, truth, pairs))
        print(f"\n{group}: {len(pairs)} pairs\n{pd.DataFrame(rows).round(3).to_string(index=False)}", flush=True)
    for cap in (0.05, 0.03):
        best = np.argsort(-prices[cap])[:8]
        print(f"priced films at {cap:.0%}: {(prices[cap] > 0.001).sum()}", {maker.movies.title.iloc[offer[b]][:30]: round(float(prices[cap][b]), 2) for b in best})


if __name__ == "__main__":
    main()
