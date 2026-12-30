"""Film facts from Wikidata (CC0). Awards, box office and review scores are left out: they reveal that a film is liked."""

from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import evaluate as ev
from fetch_plots import LINKS, WIKIDATA, call

OUT = ev.P / "facts.parquet"
PROPERTIES = {"director": "P57", "writer": "P58", "cast": "P161", "country": "P495", "language": "P364",
              "genre": "P136", "subject": "P921", "based_on": "P144"}
BATCH = 400


def fetch(job: tuple[str, list[str]]) -> list[tuple[str, str, str]]:
    kind, ids = job
    values = " ".join(f'"{x}"' for x in ids)
    query = f"SELECT ?imdb ?value WHERE {{ VALUES ?imdb {{ {values} }} ?item wdt:P345 ?imdb; wdt:{PROPERTIES[kind]} ?value }}"
    rows = call(WIKIDATA, {"query": query, "format": "json"})["results"]["bindings"]
    # Unknown values come back as blank nodes, not as links.
    return [(r["imdb"]["value"], kind, r["value"]["value"].rsplit("/", 1)[1]) for r in rows if r["value"]["type"] == "uri" and "/entity/" in r["value"]["value"]]


def main() -> None:
    films = pd.read_parquet(LINKS)
    ids = films.imdb_id.dropna().tolist()
    jobs = [(kind, ids[i:i + BATCH]) for kind in PROPERTIES for i in range(0, len(ids), BATCH)]
    with ThreadPoolExecutor(3) as pool:  # Wikidata allows five at a time per address
        rows = [row for part in pool.map(fetch, jobs) for row in part]
    facts = pd.DataFrame(rows, columns=["imdb_id", "kind", "value"]).drop_duplicates().merge(films[["movie_id", "imdb_id"]], on="imdb_id")
    facts[["movie_id", "kind", "value"]].to_parquet(OUT, index=False)
    table = facts.groupby("kind").agg(films=("movie_id", "nunique"), values=("value", "nunique"), rows=("value", "size"))
    table["known"] = (table.films / len(films)).round(3)
    new = films.movie_id[films.is_new]
    table["known_new"] = (facts[facts.movie_id.isin(new)].groupby("kind").movie_id.nunique() / len(new)).round(3)
    print(table)


if __name__ == "__main__":
    main()
