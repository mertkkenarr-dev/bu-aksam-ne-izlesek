"""Three films at once, one per level of fame: how varied are they and what does it cost? Usage: check_three.py variety|pairs|solo"""

import sys

import numpy as np
import pandas as pd

import evaluate as ev
import page_answers as pa
from check_variety import cases_of
from crowd import SAMPLE, crowd_prices
from recommend import SIMILARITY_PENALTY, Recommender, honest, with_doubt
from variety_rules import joint, like_odds

EVERYTHING = [(0, np.inf)]
RULES = {"today": (EVERYTHING, None), "no levels, cap 2%": (EVERYTHING, 0.02),
         "20k/5k, cap 4.5%": ([(20_000, np.inf), (5_000, 20_000), (0, 5_000)], 0.045), "20k/5k, cap 3%": ([(20_000, np.inf), (5_000, 20_000), (0, 5_000)], 0.03),
         "30k/8k, cap 4.5%": ([(30_000, np.inf), (8_000, 30_000), (0, 8_000)], 0.045), "30k/8k, cap 3%": ([(30_000, np.inf), (8_000, 30_000), (0, 8_000)], 0.03)}
CONTENDERS, MAX_CASES, N_VISITORS = 40, 6_000, 1_600


def level_price(maker: Recommender, crowd: dict, n_people: int, since: int, low: float, high: float, cap: float | None) -> np.ndarray:
    if cap is None:
        return maker.price(n_people, False, since)
    rows, rated = crowd["rows"], maker.films.rated
    columns = np.flatnonzero((maker.year[rows] >= since) & (rated[rows] >= low) & (rated[rows] < high))
    score = crowd["pairs" if n_people == 2 else "solo"][:, columns].astype(np.float32)
    near = np.unique(np.argpartition(-score, CONTENDERS, axis=1)[:, :CONTENDERS])
    price = np.zeros(len(rated))
    price[rows[columns[near]]] = crowd_prices(score[:, near], cap)
    return price


def three(score: np.ndarray, prices: list[np.ndarray], rated: np.ndarray, levels: list, vectors) -> list[int]:
    """Positions of three films. A level without films is filled with the best of the rest."""
    free, closest, chosen = np.isfinite(score), np.zeros(len(score)), []
    for slot in range(3):
        k = slot % len(levels)
        inside = free & (rated >= levels[k][0]) & (rated < levels[k][1])
        inside = inside if inside.any() else free
        if not inside.any():
            break
        best = int(np.argmax(np.where(inside, score - prices[k] - SIMILARITY_PENALTY * closest, -np.inf)))
        chosen.append(best)
        free[best] = False
        closest = np.maximum(closest, (vectors @ vectors[best].T).toarray().ravel())
    return chosen


def variety(maker: Recommender, crowd: dict) -> None:
    answers = pa.visitors("tune", pd.Series(maker.films.rated, maker.films.index), N_VISITORS, seed=8)
    offer = np.flatnonzero(maker.on_offer())
    index, odds = like_odds(maker, answers, offer)
    groups = {user: maker.films.rows(g) for user, g in answers.groupby("user_id").movie_id}
    early = np.array([maker.sequels.too_early([groups[u]]) for u in index])[:, offer]
    rated, vectors = maker.films.rated[offer], maker.films.vectors["tags"][offer]
    for table, n in (("pairs", 400), ("solo", 800)):
        people = cases_of("tune", table, len(index))[:n]
        score = np.where(early[people].any(1), -np.inf, joint(odds, people))
        for name, (levels, cap) in RULES.items():
            prices = [level_price(maker, crowd, people.shape[1], 1970, *level, cap)[offer] for level in levels]
            picks = np.array([three(s, prices, rated, levels, vectors) for s in score])
            share = np.sort(np.bincount(picks.ravel(), minlength=len(offer)))[::-1]
            rng = np.random.default_rng(1)
            a, b = rng.integers(0, len(picks), (2, 20_000))
            meet = np.mean([bool(set(picks[i]) & set(picks[j])) for i, j in zip(a, b) if i != j])
            print(f"{table} {name}: different films {(share > 0).sum()}, top 10 take {share[:10].sum() / share.sum():.1%}, most frequent {share[0] / len(picks):.1%} of groups, two groups share a film {meet:.1%}", flush=True)
            if table == "pairs" and cap != 0.02:
                for k in range(3):
                    top = pd.Series(picks[:, k]).value_counts().head(4)
                    print(f"    film {k + 1}:", {maker.movies.title.iloc[offer[i]][:32]: int(c) for i, c in top.items()})


def success(maker: Recommender, crowd: dict, table: str) -> None:
    answers, cases = pa.as_page(ev.load_answers("tune", pa.ASKED)), ev.load("tune", table)
    people = [c for c in ("user_a", "user_b") if c in cases]
    cases = cases[cases[people].isin(set(answers.user_id)).all(axis=1)]
    keep = np.random.default_rng(5).permutation(cases.case.unique())[:MAX_CASES]
    cases = cases[cases.case.isin(keep)].sort_values("case", kind="stable").reset_index(drop=True)
    where = maker.films.rows(cases.movie_id)
    score = sum(np.log(with_doubt(maker.taste.probability(maker.model, maker.taste.features(answers, cases[c], cases.movie_id)), maker.films.rated[where])) for c in people)
    liked = np.all([cases[c.replace("user", "rating")] >= ev.LIKED for c in people], axis=0)
    rated, quality, tags = maker.films.rated[where], maker.quality[where], maker.films.vectors["tags"][where]
    starts = np.append(np.flatnonzero(np.r_[True, np.diff(cases.case) != 0]), len(cases))
    spans = list(zip(starts, starts[1:]))
    first = cases.iloc[starts[:-1]].reset_index(drop=True)
    result = {}
    for name, (levels, cap) in RULES.items():
        prices = [level_price(maker, crowd, len(people), 0, *level, cap)[where] for level in levels]
        result[name] = np.array([liked[a:b][three(score[a:b], [p[a:b] for p in prices], rated[a:b], levels, tags[a:b])] for a, b in spans])
    result["most liked three"] = np.array([liked[a:b][np.argsort(-quality[a:b])[:3]] for a, b in spans])

    def compare(x: np.ndarray, y: np.ndarray) -> str:
        return "{:+.1%} ({:+.1%} to {:+.1%})".format(*ev.gain(first.assign(success=x.astype(float)), first.assign(success=y.astype(float))))

    for name, r in result.items():
        print(f"{table} {name}: average {r.mean():.1%}, films 1-2-3 {[f'{v:.1%}' for v in r.mean(0)]}, at least one {r.any(1).mean():.1%} | average minus most liked {compare(r.mean(1), result['most liked three'].mean(1))} | at least one minus today {compare(r.any(1), result['today'].any(1))}", flush=True)
    # The numbers people see come from before the doubt; are they right for little-known films too?
    chances = [honest(with_doubt(maker.taste.probability(maker.model, maker.taste.features(answers, cases[c], cases.movie_id)), rated), rated) for c in people]
    said = np.prod(chances, axis=0)
    levels, cap = RULES["20k/5k, cap 3%"]
    prices = [level_price(maker, crowd, len(people), 0, *level, cap)[where] for level in levels]
    picks = np.array([a + np.array(three(score[a:b], [p[a:b] for p in prices], rated[a:b], levels, tags[a:b])) for a, b in spans])
    for k, (low, high) in enumerate(levels):
        some = picks[:, k][(rated[picks[:, k]] >= low) & (rated[picks[:, k]] < high)]
        print(f"{table} film {k + 1}: said {said[some].mean():.1%}, true {liked[some].mean():.1%} ({len(some)} films)", flush=True)
    for name in ("20k/5k, cap 4.5%", "30k/8k, cap 4.5%"):
        for k, (low, high) in enumerate(RULES[name][0]):
            price = level_price(maker, crowd, len(people), 0, low, high, 0.045)[where]
            full = [(a, b) for a, b in spans if ((rated[a:b] >= low) & (rated[a:b] < high)).sum() >= 5]
            pick = lambda s: np.mean([liked[a:b][np.argmax(np.where((rated[a:b] >= low) & (rated[a:b] < high), s[a:b], -np.inf))] for a, b in full])
            print(f"{table} level {low}-{high} ({len(full)} cases with 5+ films): model {pick(score - price):.1%}, most liked of the level {pick(quality):.1%}", flush=True)


if __name__ == "__main__":
    recommender, saved = Recommender(page=True), np.load(SAMPLE)
    sample = {k: saved[k] for k in saved.files}
    variety(recommender, sample) if sys.argv[1] == "variety" else success(recommender, sample, sys.argv[1])
