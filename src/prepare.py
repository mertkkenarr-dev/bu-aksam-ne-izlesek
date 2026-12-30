"""Turn the raw MovieLens CSVs into typed Parquet files (data/raw is never modified)."""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ml-32m"
OUT = ROOT / "data" / "processed"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.sql(f"""
        COPY (SELECT userId::INT AS user_id, movieId::INT AS movie_id, rating::FLOAT AS rating,
                     to_timestamp(timestamp) AT TIME ZONE 'UTC' AS rated_at
              FROM read_csv('{RAW}/ratings.csv', header=true))
        TO '{OUT}/ratings.parquet' (FORMAT parquet)""")
    con.sql(f"""
        COPY (SELECT userId::INT AS user_id, movieId::INT AS movie_id, tag,
                     to_timestamp(timestamp) AT TIME ZONE 'UTC' AS tagged_at
              FROM read_csv('{RAW}/tags.csv', header=true, quote='"', escape='"'))
        TO '{OUT}/tags.parquet' (FORMAT parquet)""")
    # imdbId stays text: its leading zeros are part of the identifier.
    con.sql(f"""
        COPY (SELECT m.movieId::INT AS movie_id, trim(m.title) AS title,
                     try_cast(nullif(regexp_extract(trim(m.title), '\\((\\d{{4}})\\)$', 1), '') AS INT) AS year,
                     CASE WHEN m.genres = '(no genres listed)' THEN NULL
                          ELSE string_split(m.genres, '|') END AS genres,
                     'tt' || l.imdbId AS imdb_id, l.tmdbId AS tmdb_id
              FROM read_csv('{RAW}/movies.csv', header=true, all_varchar=true, quote='"', escape='"') m
              LEFT JOIN read_csv('{RAW}/links.csv', header=true, all_varchar=true) l USING (movieId))
        TO '{OUT}/movies.parquet' (FORMAT parquet)""")
    for name in ("ratings", "tags", "movies"):
        count = con.sql(f"SELECT count(*) FROM '{OUT}/{name}.parquet'").fetchall()[0][0]
        print(f"{name}: {count:,}")


if __name__ == "__main__":
    main()
