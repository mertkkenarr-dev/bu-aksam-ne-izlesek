"""Ask Wikidata what each title is (film, miniseries, TV series...), so series can be left out of the site."""

import time

import pandas as pd
import requests

import evaluate as ev

URL = "https://query.wikidata.org/sparql"
OUT = ev.P / "title_types.parquet"
BATCH = 400


def ask(ids: list[str]) -> list[dict]:
    query = f"""SELECT ?imdb ?typeLabel WHERE {{
      VALUES ?imdb {{ {" ".join(f'"{i}"' for i in ids)} }}
      ?item wdt:P345 ?imdb; wdt:P31 ?type. ?type rdfs:label ?typeLabel. FILTER(lang(?typeLabel) = "en") }}"""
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
    rows = [row for i in range(0, len(ids), BATCH) for row in ask(ids[i:i + BATCH])]
    types = films[["movie_id", "imdb_id", "title", "n_train"]].merge(pd.DataFrame(rows), left_on="imdb_id", right_on="imdb", how="left")
    types.drop(columns="imdb").to_parquet(OUT, index=False)
    print(f"{types.typeLabel.notna().groupby(types.movie_id).any().mean():.1%} of titles found")
    print(types.typeLabel.value_counts().head(60).to_string())


if __name__ == "__main__":
    main()
