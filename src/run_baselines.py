"""Stage 3: run every simple method on the tuning people. Usage: run_baselines.py [n_answers]"""

import sys

import numpy as np
import pandas as pd

import baselines as bl
import evaluate as ev


def first_match(cases, a, b, films):
    """Swiping app: walk through famous films, stop at the first one both would swipe right on."""
    match = (a > 0) & (b > 0)
    return match * 1e9 + films.rated[films.rows(cases.movie_id)]


def pair_scores(cases, answers, films, taste) -> dict[str, np.ndarray]:
    people = bl.describe(answers, films)
    a, b = (bl.features(people, films, cases[c], cases.movie_id) for c in ("user_a", "user_b"))
    both = bl.features(bl.describe(bl.pooled(answers, cases), films), films, cases.case, cases.movie_id)
    scores = {"random": np.zeros(len(cases)), "most rated": films.rated[films.rows(cases.movie_id)],
              "most liked": a.quality.to_numpy(), "first match (swipe)": first_match(cases, a.tags, b.tags, films),
              "midpoint, plain": (a.tags + b.tags).to_numpy(), "separate, plain, least misery": np.minimum(a.tags, b.tags)}
    for name in ("quality", "genres", "tags", "genres+tags"):
        pa, pb = taste.probability(name, a), taste.probability(name, b)
        if name != "quality":
            scores[f"{name}: midpoint, fair"] = taste.probability(name, both)
        for rule, combine in bl.RULES.items():
            if name == "genres+tags" or rule == "product":
                scores[f"{name}: {rule}"] = combine(pa, pb)
    return scores


def solo_scores(cases, answers, films, taste) -> dict[str, np.ndarray]:
    a = bl.features(bl.describe(answers, films), films, cases.user_a, cases.movie_id)
    return {"random": np.zeros(len(cases)), "most liked": a.quality.to_numpy(), "similar tags only": a.tags.to_numpy(),
            **{n: taste.probability(n, a) for n in ("genres", "tags", "genres+tags")}}


def new_scores(cases, answers, films, taste) -> dict[str, np.ndarray]:
    people, result = bl.describe(answers, films), 1.0
    for column in [c for c in ("user_a", "user_b") if c in cases]:
        result = result * taste.probability("new film", bl.features(people, films, cases[column], cases.movie_id))
    return {"random": np.zeros(len(cases)), "genres": result}


def table(cases, scores, baseline: str) -> pd.DataFrame:
    chosen = {name: ev.recommend(cases, lambda _, s=s: s) for name, s in scores.items()}
    rows = []
    for name, picks in chosen.items():
        success, bad, gain = ev.rate(picks), ev.rate(picks, "bad"), ev.gain(picks, chosen[baseline])
        rows.append({"method": name, "success": success[0], "low": success[1], "high": success[2], "bad": bad[0],
                     "gain": gain[0], "gain_low": gain[1], "gain_high": gain[2], **ev.diversity(picks.movie_id)})
    return pd.DataFrame(rows)


def head_to_head(cases, scores) -> None:
    """The project's question: aim at the middle of two tastes, or predict each person separately?"""
    separate = ev.recommend(cases, lambda _: scores["tags: product"])
    for name in ("midpoint, plain", "tags: midpoint, fair"):
        value, low, high = ev.gain(separate, ev.recommend(cases, lambda _, s=scores[name]: s))
        print(f"separate (tags: product) minus {name}: {value:+.3f} ({low:+.3f} to {high:+.3f})")


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else ev.MAIN_ANSWERS
    train = pd.read_parquet(ev.SPLIT / "train.parquet")
    films = bl.load_films(train)
    taste = bl.Taste(train, films, n)
    answers = ev.load_answers("tune", n)
    results = []
    for name, scorer, baseline in (("pairs", pair_scores, "most liked"), ("solo", solo_scores, "most liked"),
                                   ("solo_new", new_scores, "random"), ("pairs_new", new_scores, "random")):
        cases = ev.load("tune", name)
        visible = cases.drop(columns=[c for c in cases if c.startswith("rating")])
        scores = scorer(visible, answers, films, taste)
        if name == "pairs":
            head_to_head(cases, scores)
        results.append(table(cases, scores, baseline).assign(table=name, answers=n))
        print(f"\n{name}, {n} answers\n{results[-1].drop(columns=['table', 'answers']).round(3).to_string(index=False)}", flush=True)
    out = ev.P / "results"
    out.mkdir(exist_ok=True)
    pd.concat(results).to_parquet(out / f"03_baselines_{n}.parquet", index=False)


if __name__ == "__main__":
    main()
