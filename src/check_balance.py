"""Lesser-known films only when the model trusts them: accuracy against variety. Usage: check_balance.py variety|A|B|solo"""

import sys

import numpy as np
import pandas as pd

import evaluate as ev
import page_answers as pa
from check_three import EVERYTHING, N_VISITORS, level_price
from check_variety import cases_of
from crowd import SAMPLE
from recommend import LEVELS, Recommender, with_doubt
from variety_rules import joint, like_odds

MARGINS = (None, 0.0, 0.05, 0.1, 0.2, 0.3, np.inf)      # None: no levels at all; inf: levels are forced
SETTINGS = [(m, penalty, cap) for m in MARGINS for penalty in (0.3, 0.1) for cap in (0.02, 0.01)]
LEVEL_CAP, MAX_CASES = 0.03, 5_000


def choose(score: np.ndarray, free_price: np.ndarray, level_prices: list[np.ndarray], rated: np.ndarray, alike: np.ndarray, margin: float | None, penalty: float) -> list[int]:
    free, closest, chosen = np.isfinite(score), np.zeros(len(score)), []
    for k in range(3):
        if not free.any():
            break
        base = np.where(free, score - penalty * closest, -np.inf)
        best = int(np.argmax(base - free_price))
        if margin is not None:
            low, high = LEVELS[k]
            inside = free & (rated >= low) & (rated < high)
            if inside.any():
                other = int(np.argmax(np.where(inside, base - level_prices[k], -np.inf)))
                if score[other] >= score[best] - margin:
                    best = other
        chosen.append(best)
        free[best] = False
        closest = np.maximum(closest, alike[best])
    return chosen


def all_prices(maker: Recommender, crowd: dict, n_people: int, since: int) -> tuple[dict, list]:
    return ({cap: level_price(maker, crowd, n_people, since, *EVERYTHING[0], cap) for cap in (0.02, 0.01)},
            [level_price(maker, crowd, n_people, since, *level, LEVEL_CAP) for level in LEVELS])


def variety(maker: Recommender, crowd: dict) -> None:
    answers = pa.visitors("tune", pd.Series(maker.films.rated, maker.films.index), N_VISITORS, seed=8)
    offer = np.flatnonzero(maker.on_offer())
    index, odds = like_odds(maker, answers, offer)
    groups = {user: maker.films.rows(g) for user, g in answers.groupby("user_id").movie_id}
    early = np.array([maker.sequels.too_early([groups[u]]) for u in index])[:, offer]
    tags = maker.films.vectors["tags"][offer]
    alike, rated = (tags @ tags.T).toarray(), maker.films.rated[offer]
    people = cases_of("tune", "pairs", len(index))[:400]
    score = np.where(early[people].any(1), -np.inf, joint(odds, people))
    free, levels = all_prices(maker, crowd, 2, 1970)
    levels = [p[offer] for p in levels]
    for margin, penalty, cap in SETTINGS:
        picks = np.array([choose(s, free[cap][offer], levels, rated, alike, margin, penalty) for s in score])
        share = np.sort(np.bincount(picks.ravel(), minlength=len(offer)))[::-1]
        a, b = np.random.default_rng(1).integers(0, len(picks), (2, 20_000))
        meet = np.mean([bool(set(picks[i]) & set(picks[j])) for i, j in zip(a, b) if i != j])
        print(f"margin {margin} penalty {penalty} cap {cap}: different {(share > 0).sum()}, most frequent {share[0] / len(picks):.1%}, share a film {meet:.1%}, "
              f"median ratings {np.median(rated[picks]):.0f}, own chance {np.exp(np.take_along_axis(score, picks, 1)).mean():.1%}", flush=True)


def success(maker: Recommender, crowd: dict, part: str) -> None:
    table = "solo" if part == "solo" else "pairs"
    answers, cases = pa.as_page(ev.load_answers("tune", pa.ASKED)), ev.load("tune", table)
    people = [c for c in ("user_a", "user_b") if c in cases]
    cases = cases[cases[people].isin(set(answers.user_id)).all(axis=1)]
    if table == "pairs":
        users = np.sort(answers.user_id.unique())
        half = set(users[np.random.default_rng(12).permutation(len(users)) % 2 == (part == "B")])
        cases = cases[cases[people].isin(half).all(axis=1)]
    keep = np.random.default_rng(5).permutation(cases.case.unique())[:MAX_CASES]
    cases = cases[cases.case.isin(keep)].sort_values("case", kind="stable").reset_index(drop=True)
    where = maker.films.rows(cases.movie_id)
    score = sum(np.log(with_doubt(maker.taste.probability(maker.model, maker.taste.features(answers, cases[c], cases.movie_id)), maker.films.rated[where])) for c in people)
    liked = np.all([cases[c.replace("user", "rating")] >= ev.LIKED for c in people], axis=0)
    rated, quality, tags = maker.films.rated[where], maker.quality[where], maker.films.vectors["tags"][where]
    starts = np.append(np.flatnonzero(np.r_[True, np.diff(cases.case) != 0]), len(cases))
    spans = list(zip(starts, starts[1:]))
    first = cases.iloc[starts[:-1]].reset_index(drop=True)
    alike = [(tags[a:b] @ tags[a:b].T).toarray() for a, b in spans]
    free, levels = all_prices(maker, crowd, len(people), 0)
    free, levels = {c: p[where] for c, p in free.items()}, [p[where] for p in levels]
    base = np.array([liked[a:b][np.argsort(-quality[a:b])[:3]] for a, b in spans])
    print(f"{part}: {len(spans)} cases, most liked three {base.mean():.1%}, at least one {base.any(1).mean():.1%}", flush=True)
    for margin, penalty, cap in SETTINGS:
        r = np.array([liked[a:b][choose(score[a:b], free[cap][a:b], [p[a:b] for p in levels], rated[a:b], s, margin, penalty)] for (a, b), s in zip(spans, alike)])
        gain, low, high = ev.gain(first.assign(success=r.mean(1)), first.assign(success=base.mean(1)))
        print(f"margin {margin} penalty {penalty} cap {cap}: average {r.mean():.1%}, gain {gain:+.1%} ({low:+.1%} to {high:+.1%}), films {[f'{v:.0%}' for v in r.mean(0)]}, at least one {r.any(1).mean():.1%}", flush=True)


if __name__ == "__main__":
    recommender, saved = Recommender(page=True), np.load(SAMPLE)
    sample = {k: saved[k] for k in saved.files}
    variety(recommender, sample) if sys.argv[1] == "variety" else success(recommender, sample, sys.argv[1])
