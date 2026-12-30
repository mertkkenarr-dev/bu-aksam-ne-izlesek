"""Build the fixed test setup: who the models learn from, and what they are judged on.

Every rule here was chosen before any model existed. Changing one makes old and new results incomparable.
"""

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
OUT = P / "split"
LOCK = ROOT / "docs" / "test_lock.json"

SEED = 20261229
MIN_FILM_RATINGS = 20    # counted on training users only
NEW_FILM_SHARE = 0.10
MAX_ANSWERS = 20         # answers a visitor may give; everything after them stays hidden
MIN_HIDDEN = 10          # films to choose from in the ordinary test
MIN_HIDDEN_NEW = 5       # films to choose from in the "new film" test
N_PAIRS, N_PAIRS_NEW = 20_000, 5_000
MAX_PAIRS_PER_USER = 5   # stops a few very active users from dominating the result

# Users ending in 0 were already looked at in stage 1, so they can only be tuning users.
GROUPS = {"tune": 0, "test": 1}


def split_films(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    films = con.sql(f"""
        SELECT movie_id, count(*) AS n_train FROM ratings WHERE user_id % 10 > 1
        GROUP BY 1 HAVING count(*) >= {MIN_FILM_RATINGS} ORDER BY n_train DESC, movie_id""").df()
    # One film in every block of ten neighbours by popularity, so famous and obscure films are both represented.
    rng = np.random.default_rng(SEED)
    block = np.arange(len(films)) // round(1 / NEW_FILM_SHARE)
    order = pd.Series(rng.random(len(films))).groupby(block).rank(method="first")
    films["is_new"] = (order == 1).to_numpy()
    return films


def draw_pairs(ratings: pd.DataFrame, n_pairs: int, min_shared: int, rng: np.random.Generator) -> pd.DataFrame:
    """Random pairs of users with enough hidden films in common, one row per film they could be offered."""
    per_user = {u: (g.movie_id.to_numpy(), g.rating.to_numpy()) for u, g in ratings.sort_values("movie_id").groupby("user_id")}
    users = np.array(sorted(per_user))
    used, seen, rows = dict.fromkeys(users, 0), set(), []
    for a, b in rng.choice(users, (n_pairs * 60, 2)):
        key = (min(a, b), max(a, b))
        if a == b or key in seen or max(used[a], used[b]) >= MAX_PAIRS_PER_USER:
            continue
        (films_a, ratings_a), (films_b, ratings_b) = per_user[key[0]], per_user[key[1]]
        common, ia, ib = np.intersect1d(films_a, films_b, assume_unique=True, return_indices=True)
        if len(common) < min_shared:
            continue
        rows.append(pd.DataFrame({"case": len(seen), "user_a": key[0], "user_b": key[1], "movie_id": common,
                                  "rating_a": ratings_a[ia], "rating_b": ratings_b[ib]}))
        seen.add(key)
        used[a] += 1
        used[b] += 1
        if len(seen) == n_pairs:
            break
    return pd.concat(rows, ignore_index=True)


def solo_cases(ratings: pd.DataFrame, min_films: int) -> pd.DataFrame:
    enough = ratings.groupby("user_id").movie_id.transform("size") >= min_films
    solo = ratings[enough].sort_values(["user_id", "movie_id"])
    return pd.DataFrame({"case": pd.factorize(solo.user_id)[0], "user_a": solo.user_id, "movie_id": solo.movie_id,
                         "rating_a": solo.rating}).reset_index(drop=True)


def build_group(con: duckdb.DuckDBPyConnection, name: str, last_digit: int) -> None:
    ratings = con.sql(f"""SELECT user_id, movie_id, rating, is_new FROM ratings JOIN films USING (movie_id)
                          WHERE user_id % 10 = {last_digit} ORDER BY 1, 2""").df()
    rng = np.random.default_rng([SEED, last_digit])
    ratings["key"] = rng.random(len(ratings))
    old = ratings[~ratings.is_new].sort_values(["user_id", "key"])
    old["position"] = old.groupby("user_id").cumcount()

    answers = old[old.position < MAX_ANSWERS][["user_id", "position", "movie_id", "rating"]]
    complete = answers.groupby("user_id").movie_id.transform("size") == MAX_ANSWERS
    answers = answers[complete]
    hidden = old[(old.position >= MAX_ANSWERS)]
    new = ratings[ratings.is_new & ratings.user_id.isin(answers.user_id)]

    tables = {"answers": answers, "solo": solo_cases(hidden, MIN_HIDDEN), "solo_new": solo_cases(new, MIN_HIDDEN_NEW),
              "pairs": draw_pairs(hidden, N_PAIRS, MIN_HIDDEN, rng),
              "pairs_new": draw_pairs(new, N_PAIRS_NEW, MIN_HIDDEN_NEW, rng)}
    for table, frame in tables.items():
        frame.to_parquet(OUT / f"{name}_{table}.parquet", index=False)
        cases = frame.case.nunique() if "case" in frame else frame.user_id.nunique()
        print(f"{name:5} {table:10} cases {cases:>7,}  rows {len(frame):>10,}")


def fingerprint(path: Path) -> str:
    """Hash the values, not the file: Parquet bytes can change with the library version."""
    frame = pd.read_parquet(path)
    return hashlib.sha256(pd.util.hash_pandas_object(frame, index=False).to_numpy().tobytes()).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.sql(f"CREATE VIEW ratings AS SELECT * FROM '{P}/ratings.parquet'")
    films = split_films(con)
    con.register("films", films)
    films.to_parquet(OUT / "films.parquet", index=False)
    con.sql(f"""COPY (SELECT user_id, movie_id, rating FROM ratings JOIN films USING (movie_id)
                      WHERE user_id % 10 > 1 AND NOT is_new ORDER BY 1, 2) TO '{OUT}/train.parquet' (FORMAT parquet)""")
    print(f"films {len(films):,}, treated as new {films.is_new.sum():,}")
    for name, digit in GROUPS.items():
        build_group(con, name, digit)

    prints = {path.name: fingerprint(path) for path in sorted(OUT.glob("*.parquet"))}
    if LOCK.exists():
        if json.loads(LOCK.read_text())["files"] != prints:
            raise SystemExit("The rebuilt test differs from the locked one")
        print("matches the locked test")
    elif "--lock" in sys.argv:
        settings = {"seed": SEED, "min_film_ratings": MIN_FILM_RATINGS, "new_film_share": NEW_FILM_SHARE,
                    "max_answers": MAX_ANSWERS, "min_hidden": MIN_HIDDEN, "min_hidden_new": MIN_HIDDEN_NEW,
                    "pairs": N_PAIRS, "pairs_new": N_PAIRS_NEW, "max_pairs_per_user": MAX_PAIRS_PER_USER}
        LOCK.write_text(json.dumps({"locked_on": date.today().isoformat(), "settings": settings, "files": prints}, indent=2))
        print("locked")
    else:
        print("not locked yet, run with --lock")


if __name__ == "__main__":
    main()
