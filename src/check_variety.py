"""Mix 'personal difference' with 'crowd price' and measure what variety costs. Usage: check_variety.py pairs|solo

Learned on held-out training people; everything printed is about tuning people.
"""

import sys

import numpy as np
import pandas as pd

import baselines as bl
import evaluate as ev
from compare_catalogue_ranking import people_and_hidden
from recommend import DEFAULT_SINCE, MODEL, Recommender, with_doubt
from variety_rules import N_PAIRS, N_PEOPLE, crowd_prices, joint, judge, like_odds

RULES = [(0, 0.05), (0, 0.03), (0.25, 0.03), (0.5, 0.05), (0.5, 0.03), (0.5, 0.02), (0.75, 0.03)]


def cases_of(group: str, table: str, n: int) -> np.ndarray:
    rng = np.random.default_rng(4)
    if table == "solo":
        return np.arange(n)[:, None]
    pairs = np.stack([rng.permutation(n) for _ in range(4)]).reshape(2, -1).T[:N_PAIRS]
    return pairs[pairs[:, 0] != pairs[:, 1]]


def main() -> None:
    table, maker = sys.argv[1], Recommender()
    films, everything = maker.films, np.arange(len(maker.films.index))
    offer = np.flatnonzero(maker.worth_offering & (maker.year >= DEFAULT_SINCE))
    answers, _ = people_and_hidden("holdout", N_PEOPLE)
    index, odds = like_odds(maker, answers, everything)
    average = odds.clip(-8).mean(0)
    odds, people = odds[:, offer], cases_of("holdout", table, len(index))
    prices = {}
    for part, cap in RULES:
        prices[part, cap] = np.zeros(len(everything), np.float32)
        prices[part, cap][offer] = crowd_prices(joint(odds - part * average[offer], people), cap)

    answers, hidden = people_and_hidden("tune", N_PEOPLE)
    index, odds = like_odds(maker, answers, offer)
    truth = np.zeros((len(index), len(everything)), np.int8)
    truth[index.get_indexer(hidden.user_id), films.rows(hidden.movie_id)] = 1 + (hidden.rating >= ev.LIKED)
    truth, people = truth[:, offer], cases_of("tune", table, len(index))
    plain = joint(odds, people)
    rows = [judge("none", plain.argmax(1), plain, truth, people)]
    for (part, cap), price in prices.items():
        rows.append(judge(f"personal {part}, cap {cap:.0%}", (joint(odds - part * average[offer], people) - price[offer]).argmax(1), plain, truth, people))
    pd.set_option("display.width", 220)
    print(f"\nwhole catalogue, {table}, {len(people)} cases\n{pd.DataFrame(rows).round(3).to_string(index=False)}", flush=True)

    cases, answers = ev.load("tune", table), ev.load_answers("tune")
    where = films.rows(cases.movie_id)
    logit = [bl.logit(np.clip(with_doubt(maker.taste.probability(MODEL, maker.taste.features(answers, cases[c], cases.movie_id)), films.rated[where]), 1e-6, 1 - 1e-6))
             for c in ("user_a", "user_b") if c in cases]
    score = lambda part, price: sum(-np.logaddexp(0, -(o - part * average[where])) for o in logit) - price[where]
    base = ev.recommend(cases, lambda _: score(0, np.zeros(len(everything))))
    liked = ev.recommend(cases, lambda _: maker.quality[where])
    print(f"\nlocked test, {table}\nnone {base.success.mean():.3f}")
    for (part, cap), price in prices.items():
        pick = ev.recommend(cases, lambda _: score(part, price))
        print(f"personal {part}, cap {cap:.0%}: {pick.success.mean():.3f} bad {pick.bad.mean():.3f}  cost " + "{:+.1%} ({:+.1%} to {:+.1%})".format(*ev.gain(pick, base))
              + "  vs most liked " + "{:+.1%} ({:+.1%} to {:+.1%})".format(*ev.gain(pick, liked)), flush=True)


if __name__ == "__main__":
    main()
