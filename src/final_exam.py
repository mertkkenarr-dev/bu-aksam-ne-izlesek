"""The exact recommendation of the site, judged once on the locked people.

Usage: final_exam.py rehearse | freeze | open      (rehearse uses the tuning people and touches no lock)
"""

import hashlib
import json
import sys

import numpy as np
import pandas as pd

import evaluate as ev
import page_answers as pa
from check_balance import choose
from recommend import ANY_LEVEL, LEVEL_MARGIN, LEVEL_PRICES, SIMILARITY_PENALTY, Recommender, honest, with_doubt
from split import fingerprint

FROZEN, RESULT = ev.ROOT / "docs" / "frozen.json", ev.ROOT / "reports" / "final_exam.json"
CODE = ["final_exam.py", "check_balance.py", "recommend.py", "page_answers.py", "page_taste.py", "sequels.py", "tastenet.py", "evaluate.py"]


def fingerprints() -> dict[str, str]:
    files = [ev.ROOT / "src" / name for name in CODE] + sorted((ev.P / "models").glob("*")) + [LEVEL_PRICES] + [ev.ROOT / "web" / "public" / "data" / n for n in ("model.bin", "model.json", "films.json", "crowd.bin")]
    lock = json.loads((ev.ROOT / "docs" / "test_lock.json").read_text())["files"]
    for name, expected in lock.items():
        if fingerprint(ev.SPLIT / name) != expected:
            raise ValueError(f"{name} is not the file that was locked")
    return {str(f.relative_to(ev.ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in dict.fromkeys(files) if f.is_file()}


def show(name: str, result: tuple[float, float, float], sign: str = "") -> list[float]:
    print(f"  {name}: " + "{:{s}.1%} ({:{s}.1%} to {:{s}.1%})".format(*result, s=sign), flush=True)
    return [round(float(x), 4) for x in result]


def exam(maker: Recommender, group: str, table: str) -> dict:
    answers, cases = pa.as_page(ev.load_answers(group, pa.ASKED)), ev.load(group, table)
    people = [c for c in ("user_a", "user_b") if c in cases]
    everyone = cases.case.nunique()
    cases = cases[cases[people].isin(set(answers.user_id)).all(axis=1)].sort_values("case", kind="stable").reset_index(drop=True)
    where, rated = maker.films.rows(cases.movie_id), maker.films.rated
    chance = [with_doubt(maker.taste.probability(maker.model, maker.taste.features(answers, cases[c], cases.movie_id)), rated[where]) for c in people]
    score = sum(np.log(c) for c in chance)
    index = pd.Index(answers.user_id.unique())
    films_of = {u: maker.films.rows(f) for u, f in answers.groupby("user_id").movie_id}
    early = np.array([maker.sequels.too_early([films_of[u]]) for u in index])
    # A thousand below everything else: a sequel only comes when a short list holds nothing better.
    score = score - 1000 * np.any([early[index.get_indexer(cases[c]), where] for c in people], axis=0)

    prices = pd.read_parquet(LEVEL_PRICES)
    prices = prices[(prices.n_people == len(people)) & (prices.since == 0)]
    table_of = {}
    for level in (ANY_LEVEL, 0, 1, 2):
        some, full = prices[prices.level == level], np.zeros(len(rated))
        full[maker.films.rows(some.movie_id)] = some.price
        table_of[level] = full[where]
    ratings = cases[[c.replace("user", "rating") for c in people]].to_numpy()
    liked, bad = (ratings >= ev.LIKED).all(1), (ratings <= ev.DISLIKED).any(1)
    said = np.prod([honest(c, rated[where]) for c in chance], axis=0)
    tags, fame, quality = maker.films.vectors["tags"][where], rated[where], maker.quality[where]
    starts = np.append(np.flatnonzero(np.r_[True, np.diff(cases.case) != 0]), len(cases))
    first, picks, popular = cases.iloc[starts[:-1]].reset_index(drop=True), [], []
    for a, b in zip(starts, starts[1:]):
        t = tags[a:b]
        picks.append(a + np.array(choose(score[a:b], table_of[ANY_LEVEL][a:b], [table_of[k][a:b] for k in range(3)], fame[a:b], (t @ t.T).toarray(), LEVEL_MARGIN, SIMILARITY_PENALTY)))
        popular.append(a + np.argsort(-quality[a:b], kind="stable")[:3])
    picks, popular = np.array(picks), np.array(popular)
    as_cases = lambda values: first.assign(success=values.astype(float))
    ours, theirs = liked[picks], liked[popular]
    print(f"{group} {table}: {len(picks)} of {everyone} cases (the rest loved none of their answers)", flush=True)
    result = {"cases": len(picks),
              "film 1": show("film 1", ev.rate(as_cases(ours[:, 0]))), "most liked film": show("most liked film", ev.rate(as_cases(theirs[:, 0]))),
              "film 1 gain": show("film 1 gain", ev.gain(as_cases(ours[:, 0]), as_cases(theirs[:, 0])), "+"),
              "three": show("average of three", ev.rate(as_cases(ours.mean(1)))), "most liked three": show("most liked three", ev.rate(as_cases(theirs.mean(1)))),
              "three gain": show("three gain", ev.gain(as_cases(ours.mean(1)), as_cases(theirs.mean(1))), "+"),
              "at least one": show("at least one of three", ev.rate(as_cases(ours.any(1)))), "most liked at least one": show("same for most liked three", ev.rate(as_cases(theirs.any(1)))),
              "bad film 1": show("film 1 disliked by somebody", ev.rate(as_cases(bad[picks[:, 0]]))), "bad most liked": show("same for most liked film", ev.rate(as_cases(bad[popular[:, 0]]))),
              "said": round(float(said[picks].mean()), 4), "true": round(float(ours.mean()), 4)}
    print(f"  chance shown {result['said']:.1%}, true {result['true']:.1%}; passes +5: {ev.passes(result['film 1 gain'])}", flush=True)
    return result


def main() -> None:
    step = sys.argv[1]
    if step == "freeze":
        FROZEN.write_text(json.dumps(fingerprints(), indent=2) + "\n")
        return print(f"froze {len(json.loads(FROZEN.read_text()))} files")
    if step == "rehearse":
        maker = Recommender(page=True)
        return print(json.dumps({t: exam(maker, "tune", t) for t in ("pairs", "solo")}))
    if step != "open" or json.loads(FROZEN.read_text()) != fingerprints():
        raise PermissionError("Something changed after the freeze")
    maker = Recommender(page=True)
    ev.open_final_test("Everything frozen in docs/frozen.json")
    RESULT.write_text(json.dumps({t: exam(maker, "test", t) for t in ("pairs", "solo")}, indent=2) + "\n")


if __name__ == "__main__":
    main()
