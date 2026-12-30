"""Which film continues which, and who directed it, from Wikidata (CC0). A second film is not offered to someone who never showed the first."""

from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import evaluate as ev
from fetch_plots import LINKS, WIKIDATA, call

FOLLOWS, DIRECTORS = ev.P / "follows.parquet", ev.P / "directors.parquet"
BATCH = 300
QUERIES = {
    # Wikidata writes the order either on the film itself or next to its series.
    "follows": """SELECT ?imdb ?value WHERE {{ VALUES ?imdb {{ {ids} }} ?film wdt:P345 ?imdb .
                  {{ ?film wdt:P155 ?before }} UNION {{ ?film p:P179/pq:P155 ?before }} ?before wdt:P345 ?value }}""",
    "director": """SELECT ?imdb ?value WHERE {{ VALUES ?imdb {{ {ids} }} ?film wdt:P345 ?imdb; wdt:P57 ?who .
                   ?who rdfs:label ?value FILTER(LANG(?value) = "en") }}"""}


def fetch(job: tuple[str, list[str]]) -> list[tuple[str, str, str]]:
    kind, ids = job
    query = QUERIES[kind].format(ids=" ".join(f'"{x}"' for x in ids))
    return [(kind, r["imdb"]["value"], r["value"]["value"]) for r in call(WIKIDATA, {"query": query, "format": "json"})["results"]["bindings"]]


def main() -> None:
    films = pd.read_parquet(LINKS)[["movie_id", "imdb_id"]].dropna()
    ids = films.imdb_id.tolist()
    jobs = [(kind, ids[i:i + BATCH]) for kind in QUERIES for i in range(0, len(ids), BATCH)]
    with ThreadPoolExecutor(3) as pool:
        rows = pd.DataFrame([r for part in pool.map(fetch, jobs) for r in part], columns=["kind", "imdb_id", "value"]).drop_duplicates()
    rows = rows.merge(films, on="imdb_id")
    before = rows[rows.kind == "follows"].merge(films.rename(columns={"imdb_id": "value", "movie_id": "before_id"}), on="value")
    before[["movie_id", "before_id"]].to_parquet(FOLLOWS, index=False)
    rows[rows.kind == "director"][["movie_id", "value"]].rename(columns={"value": "name"}).to_parquet(DIRECTORS, index=False)
    print(len(before), "follow links;", rows[rows.kind == "director"].movie_id.nunique(), "films with a director")


if __name__ == "__main__":
    main()
