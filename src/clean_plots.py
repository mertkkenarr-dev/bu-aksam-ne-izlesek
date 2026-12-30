"""Turn raw Wikipedia markup into plain plot text, one row per film."""

import re
from concurrent.futures import ProcessPoolExecutor

import mwparserfromhell
import pandas as pd

import evaluate as ev
from fetch_plots import LINKS, PAGES

OUT = ev.P / "plots.parquet"
MIN_WORDS = 30
DROP_TAGS = {"ref", "gallery", "table", "timeline", "math"}
LEFTOVER = re.compile(r"^\s*(?:thumb|right|left|upright|\d+px)\|.*$|^=+.*?=+\s*$|__\w+__", re.M)


def clean(markup: str) -> str:
    code = mwparserfromhell.parse(re.sub(r"<!--.*?-->", "", markup, flags=re.S))
    for tag in code.filter_tags(matches=lambda t: str(t.tag).lower() in DROP_TAGS):
        try:
            code.remove(tag)
        except ValueError:
            pass  # already gone together with the tag around it
    for link in code.filter_wikilinks(matches=lambda l: re.match(r"\s*(file|image|category):", str(l.title), re.I)):
        try:
            code.remove(link)
        except ValueError:
            pass  # nested inside a removed link
    text = LEFTOVER.sub(" ", code.strip_code(normalize=True, collapse=True))
    return re.sub(r"\s+", " ", text).strip()


def clean_or_none(markup) -> str | None:
    return clean(markup) if isinstance(markup, str) else None


def main() -> None:
    pages = pd.read_json(PAGES, lines=True).drop_duplicates("page", keep="last")
    with ProcessPoolExecutor(6) as pool:
        pages["plot"] = list(pool.map(clean_or_none, pages["plot"], chunksize=200))
    films = pd.read_parquet(LINKS).merge(pages[["page", "revision", "plot"]], on="page", how="left")
    # Two films sharing one page (a remake, a series) would get the same story; neither can be trusted.
    shared = films.page.notna() & films.page.duplicated(keep=False)
    films.loc[shared, "plot"] = None
    films["words"] = films["plot"].str.split().str.len().fillna(0).astype(int)
    films.loc[films.words < MIN_WORDS, "plot"] = None
    # Different titles that redirect to one page end up with the same text.
    films.loc[films["plot"].notna() & films["plot"].duplicated(keep=False), "plot"] = None
    films.to_parquet(OUT, index=False)

    films["group"] = pd.cut(films.n_train, [0, 99, 999, 1e9], labels=["20-99 ratings", "100-999", "1000+"])
    films.loc[films.year >= 2020, "recent"] = True
    print(f"shared pages {shared.sum()}, plots {films["plot"].notna().sum():,} of {len(films):,}")
    print(films.groupby("group", observed=True).agg(films=("movie_id", "size"), page=("page", lambda s: s.notna().mean()),
                                                    plot=("plot", lambda s: s.notna().mean()), words=("words", "median")).round(2))
    print("treated as new:", round(films[films.is_new]["plot"].notna().mean(), 3), " 2020 and later:", round(films[films.recent.notna()]["plot"].notna().mean(), 3))
    missing = pages[pages["plot"].isna() & pages.revision.notna()]
    print("headings on pages without a plot:", missing.headings.explode().value_counts().head(25).to_dict())


if __name__ == "__main__":
    main()
