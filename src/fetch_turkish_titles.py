"""Turkish film names from Wikidata, so people recognise films."""

import time

import pandas as pd
import requests

import evaluate as ev

URL = "https://query.wikidata.org/sparql"
OUT = ev.P / "turkish_titles.parquet"
BATCH = 400


def ask(ids: list[str]) -> list[dict]:
    query = f"""SELECT ?imdb ?tr WHERE {{ VALUES ?imdb {{ {" ".join(f'"{i}"' for i in ids)} }}
      ?item wdt:P345 ?imdb; rdfs:label ?tr. FILTER(lang(?tr) = "tr") }}"""
    for _ in range(5):
        reply = requests.post(URL, data={"query": query, "format": "json"}, timeout=60,
                              headers={"User-Agent": "movie-research-script/0.1"})
        if reply.status_code == 200:
            return [{k: v["value"] for k, v in row.items()} for row in reply.json()["results"]["bindings"]]
        time.sleep(int(reply.headers.get("Retry-After", 10)))
    raise RuntimeError(f"Wikidata kept answering {reply.status_code}")


def main() -> None:
    films = pd.read_parquet(ev.SPLIT / "films.parquet").merge(pd.read_parquet(ev.P / "movies.parquet"), on="movie_id")
    ids = films.imdb_id.dropna().tolist()
    rows = pd.DataFrame([row for i in range(0, len(ids), BATCH) for row in ask(ids[i:i + BATCH])]).drop_duplicates("imdb")
    names = films.merge(rows, left_on="imdb_id", right_on="imdb")[["movie_id", "title", "tr", "n_train"]]
    names.to_parquet(OUT, index=False)
    top = films.nlargest(1000, "n_train").movie_id
    print(f"all {len(names) / len(films):.0%}, top 1000 {top.isin(names.movie_id).mean():.0%}")
    print(names.nlargest(40, "n_train")[["title", "tr"]].to_string(index=False))


if __name__ == "__main__":
    main()
