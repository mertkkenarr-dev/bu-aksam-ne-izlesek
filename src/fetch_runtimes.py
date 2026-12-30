"""Running times from Wikidata, in minutes."""

import pandas as pd

import evaluate as ev
from fetch_plots import WIKIDATA, call

OUT = ev.P / "runtimes.parquet"


def main() -> None:
    films = pd.read_parquet(ev.SPLIT / "films.parquet").merge(pd.read_parquet(ev.P / "movies.parquet"), on="movie_id")
    ids, rows = films.imdb_id.dropna().tolist(), []
    for i in range(0, len(ids), 400):
        values = " ".join(f'"{x}"' for x in ids[i:i + 400])
        # The normalised value is always in seconds, whatever unit an editor typed.
        query = f"""SELECT ?imdb ?seconds WHERE {{ VALUES ?imdb {{ {values} }} ?item wdt:P345 ?imdb;
                    p:P2047/psn:P2047/wikibase:quantityAmount ?seconds }}"""
        rows += [(r["imdb"]["value"], float(r["seconds"]["value"]) / 60)
                 for r in call(WIKIDATA, {"query": query, "format": "json"})["results"]["bindings"]]
    times = pd.DataFrame(rows, columns=["imdb_id", "minutes"]).query("30 <= minutes <= 400")
    # Several cuts of one film are listed; the shortest is usually the cinema version.
    result = films[["movie_id", "imdb_id", "title", "n_train"]].merge(times.groupby("imdb_id").minutes.min().reset_index(), on="imdb_id")
    result["minutes"] = result.minutes.round().astype(int)
    result.to_parquet(OUT, index=False)
    print(f"{len(result) / len(films):.0%} of films, {films.nlargest(3000, 'n_train').movie_id.isin(result.movie_id).mean():.0%} of the 3,000 most famous")
    print(result.nlargest(12, "n_train")[["title", "minutes"]].to_string(index=False))


if __name__ == "__main__":
    main()
