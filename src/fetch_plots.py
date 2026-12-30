"""Download the plot section of every film's English Wikipedia page. Safe to stop and start again.

Only the plot is kept: sections such as "Reception" or "Awards" would tell the model that a film is liked.
Text is CC BY-SA 4.0; the page title and revision are stored so the source can be credited.
"""

import json
import re
import time
from urllib.parse import unquote

import pandas as pd
import requests

import evaluate as ev

RAW = ev.ROOT / "data" / "raw" / "wikipedia"
LINKS, PAGES = RAW / "links.parquet", RAW / "plots.jsonl"
WIKIDATA, WIKIPEDIA = "https://query.wikidata.org/sparql", "https://en.wikipedia.org/w/api.php"
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "film-plot-research/0.1 (non-commercial research)"
SECTION = re.compile(r"^==\s*([^=\n]+?)\s*==[ \t]*$", re.M)
PLOT = re.compile(r"^(the )?(plot|synopsis|premise|story|storyline|summary|content|contents|overview|segments|narrative)\b", re.I)


def call(url: str, data: dict) -> dict:
    for attempt in range(6):
        try:
            reply = SESSION.post(url, data=data, timeout=90)
            if reply.status_code == 200:
                return reply.json()
            wait = int(reply.headers.get("Retry-After", 10 * (attempt + 1)))
        except (requests.ConnectionError, requests.Timeout):
            wait = 10 * (attempt + 1)
        time.sleep(wait + 1)
    raise RuntimeError(f"{url} did not answer after six tries")


def find_links() -> pd.DataFrame:
    films = pd.read_parquet(ev.SPLIT / "films.parquet").merge(pd.read_parquet(ev.P / "movies.parquet"), on="movie_id")
    ids, rows = films.imdb_id.dropna().tolist(), []
    for i in range(0, len(ids), 400):
        values = " ".join(f'"{x}"' for x in ids[i:i + 400])
        query = f"""SELECT ?imdb ?page WHERE {{ VALUES ?imdb {{ {values} }} ?item wdt:P345 ?imdb.
                    ?page schema:about ?item; schema:isPartOf <https://en.wikipedia.org/> }}"""
        rows += [(r["imdb"]["value"], unquote(r["page"]["value"].split("/wiki/", 1)[1]).replace("_", " "))
                 for r in call(WIKIDATA, {"query": query, "format": "json"})["results"]["bindings"]]
    links = pd.DataFrame(rows, columns=["imdb_id", "page"]).drop_duplicates("imdb_id")
    return films[["movie_id", "imdb_id", "title", "year", "n_train", "is_new"]].merge(links, on="imdb_id", how="left")


def plot_section(text: str) -> tuple[str | None, list[str]]:
    marks = list(SECTION.finditer(text))
    for mark, after in zip(marks, [*marks[1:], None]):
        if PLOT.match(mark[1]):
            return text[mark.end():after.start() if after else None].strip(), [m[1] for m in marks]
    return None, [m[1] for m in marks]


def fetch(titles: list[str]) -> list[dict]:
    query = {"action": "query", "prop": "revisions", "rvprop": "ids|content", "rvslots": "main", "redirects": 1,
             "format": "json", "formatversion": 2, "titles": "|".join(titles)}
    asked, found, extra = {t: t for t in titles}, {}, {}
    while True:
        reply = call(WIKIPEDIA, query | extra)
        for step in ("normalized", "redirects"):
            moved = {m["from"]: m["to"] for m in reply["query"].get(step, [])}
            asked = {t: moved.get(now, now) for t, now in asked.items()}
        for page in reply["query"]["pages"]:
            if "revisions" in page:
                found[page["title"]] = page["revisions"][0]
        if "continue" not in reply:
            break
        extra = reply["continue"]  # large pages arrive in several parts
    result = []
    for title, now in asked.items():
        revision = found.get(now)
        plot, headings = plot_section(revision["slots"]["main"]["content"]) if revision else (None, [])
        result.append({"page": title, "revision": revision and revision["revid"], "plot": plot, "headings": headings})
    return result


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    if not LINKS.exists():
        find_links().to_parquet(LINKS, index=False)
    links = pd.read_parquet(LINKS)
    print(f"pages found for {links.page.notna().sum():,} of {len(links):,} films", flush=True)
    done = {json.loads(line)["page"] for line in PAGES.open()} if PAGES.exists() else set()
    todo = sorted(set(links.page.dropna()) - done)
    with PAGES.open("a") as out:
        for i in range(0, len(todo), 50):
            out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in fetch(todo[i:i + 50]))
            out.flush()
            if i % 1000 == 0:
                print(f"{i:,} of {len(todo):,}", flush=True)
            time.sleep(0.5)
    print("finished")


if __name__ == "__main__":
    main()
