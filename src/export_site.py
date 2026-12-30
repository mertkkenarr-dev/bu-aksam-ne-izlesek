"""Everything the site needs, small enough for a phone: film cards, the two parts of the model, and the repetition rules.

Writes web/public/data/ and the examples that the site's tests must reproduce (web/src/lib/__fixtures__).
"""

import json
import re

import numpy as np
import pandas as pd

import evaluate as ev
from crowd import SAMPLE
from fetch_plots import LINKS
from filters import MOODS, SENSITIVE
from insight import REFERENCE, Teller
from page_answers import visitors
from recommend import LEVEL_MARGIN, LEVEL_PRICES, LEVELS, MIN_LEVEL, Recommender, honest
from traits import TRAITS
from titles import clean_turkish, tidy
from wall import NEAR, Wall

WEB = ev.ROOT / "web"
OUT, FIXTURES = WEB / "public" / "data", WEB / "src" / "lib" / "__fixtures__"
MIN_RATED = 500          # films people can pick; everything on offer is included as well
N_SAMPLE = 500           # people kept for pricing a filter on the spot
FLOOR = 6.0              # log chances below -6 never win; the rest is stored in 255 steps
LABELS = [*(("mood", m) for m in MOODS), ("tearful", "yes"), ("tearful", "no"), ("ending", "happy"), ("ending", "sad"),
          ("effort", "easy"), ("effort", "focus"), ("pace", "slow"), *(("sensitive", s) for s in SENSITIVE)]


def bits(columns: list[np.ndarray]) -> np.ndarray:
    return sum(np.asarray(c).astype(np.int64) << i for i, c in enumerate(columns))


def to_int8(table: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One scale per film keeps the error far below anything that could change a recommendation."""
    scale = np.abs(table).max(axis=1) / 127
    return np.round(table / scale[:, None]).astype(np.int8), scale.astype(np.float32)


def film_cards(maker: Recommender, teller: Teller, rows: np.ndarray) -> list[dict]:
    turkish = pd.read_parquet(ev.P / "turkish_titles.parquet").set_index("movie_id").tr
    directors = pd.read_parquet(ev.P / "directors.parquet").groupby("movie_id").name.agg(lambda n: ", ".join(n[:2]))
    links = pd.read_parquet(LINKS).set_index("movie_id").page
    f = maker.filters
    label = bits([f.labels.get(pair, np.zeros(len(f.index), bool)) for pair in LABELS])
    genre, language = bits(list(teller.genre.T)), np.where(f.language["english"], 1, np.where(f.language["other"], 2, 0))
    careful_slow = maker.films.index.isin(teller.labelled["slow"])
    cards = []
    for row in rows:
        movie_id = int(maker.films.index[row])
        title = re.sub(r"\s*\(\d{4}\)\s*$", "", tidy(maker.movies.title.iloc[row]))
        # "Amelie (Fabuleux destin d'Amélie Poulain, Le)": the part in brackets does not fit on a card.
        title = re.sub(r"\s*\((?!\d).*$", "", title) or title
        name = clean_turkish(turkish.get(movie_id))
        card = {"id": movie_id, "t": tidy(title), "y": int(maker.year[row]), "g": int(genre[row]), "r": int(maker.films.rated[row]),
                "s": round(float(f.stars[row]), 4), "l": int(label[row]), "k": int(f.checked[row]), "n": int(language[row]),
                "o": int(maker.worth_offering[row]), "x": np.flatnonzero(teller.finder.has[row]).tolist()}
        if name and name != title:
            card["tr"] = name
        if not np.isnan(maker.minutes[row]):
            card["m"] = int(maker.minutes[row])
        if movie_id in directors.index:
            card["d"] = directors[movie_id]
        if isinstance(links.get(movie_id), str):
            card["w"] = links[movie_id]
        if maker.sequels.place[row]:
            card["q"] = int(maker.sequels.place[row])
        card["f"] = int(maker.films.index[maker.sequels.first[row]])
        if careful_slow[row]:
            card["z"] = 1
        cards.append(card)
    return cards


def main() -> None:
    maker = Recommender(page=True)
    teller, wall = Teller(maker), Wall(maker)
    rows = np.flatnonzero(maker.allowed & (maker.worth_offering | (maker.films.rated >= MIN_RATED)))
    rows = rows[np.argsort(-maker.films.rated[rows], kind="stable")]
    OUT.mkdir(parents=True, exist_ok=True)
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (OUT / "films.json").write_text(json.dumps(film_cards(maker, teller, rows), ensure_ascii=False, separators=(",", ":")))

    net, model = maker.taste.net, maker.taste.models[maker.model]
    weights = {k: v.numpy() for k, v in net.state_dict().items()}
    parts: list[tuple[str, np.ndarray]] = []
    for name in ("film_in", "film_out"):
        table, scale = to_int8(weights[f"{name}.weight"][rows])
        parts += [(name, table), (f"{name}_scale", scale)]
    parts.append(("film_bias", weights["film_bias.weight"][rows].ravel().astype(np.float32)))
    for name in ("level.weight", "mix.0.weight", "mix.0.bias", "mix.2.weight", "mix.2.bias", "person.0.weight", "person.0.bias",
                 "person.2.weight", "person.2.bias", "person.4.weight", "person.4.bias"):
        parts.append((name, weights[name].astype(np.float32)))
    tags = maker.films.vectors["tags"][rows].tocsr()
    parts += [("tag_start", tags.indptr.astype(np.uint32)), ("tag_column", tags.indices.astype(np.uint16)), ("tag_value", np.round(tags.data * 65535).astype(np.uint16))]
    reference = np.load(REFERENCE)
    parts.append(("typical", reference["typical"][rows].astype(np.float32)))

    blob, layout = bytearray(), {}
    for name, table in parts:
        blob += b"\0" * (-len(blob) % 4)
        layout[name] = {"at": len(blob), "shape": list(table.shape), "type": table.dtype.name}
        blob += table.tobytes()
    (OUT / "model.bin").write_bytes(blob)

    sample = np.load(SAMPLE)
    offered = pd.Index(rows).get_indexer(sample["rows"])
    # The solo part holds log(chance); two of them added up make a pair, so pairs need no table of their own.
    crowd = np.round(np.clip(sample["solo"][:N_SAMPLE] + FLOOR, 0, FLOOR) / FLOOR * 255).astype(np.uint8)
    (OUT / "crowd.bin").write_bytes(offered.astype(np.uint16).tobytes() + crowd.tobytes())

    prices = pd.read_parquet(LEVEL_PRICES)
    header = {"layout": layout, "films": len(rows), "coefficients": {"tags": float(model.coef_[0][0]), "net": float(model.coef_[0][1]), "start": float(model.intercept_[0])},
              "crowd": {"people": N_SAMPLE, "films": len(offered), "floor": FLOOR},
              "levels": [low for low, _ in LEVELS], "minLevel": MIN_LEVEL, "levelMargin": LEVEL_MARGIN,
              "prices": [{"people": int(n), "since": int(s), "level": int(k), "films": p.movie_id.tolist(), "price": p.price.round(4).tolist()} for (n, s, k), p in prices.groupby(["n_people", "since", "level"])],
              "usualTraits": teller.finder.usual.round(5).tolist(), "usualGenres": np.asarray(teller.usual_genre).round(5).tolist(), "closeness": reference["cuts"].round(4).tolist()}
    (OUT / "model.json").write_text(json.dumps(header, separators=(",", ":")))

    traits = [{"key": k, "films": t.films, "says": t.says, "plain": t.plain} for k, t in TRAITS.items()]
    (FIXTURES.parent / "traits.json").write_text(json.dumps(traits, ensure_ascii=False, indent=2) + "\n")
    write_fixtures(maker, teller, wall, rows)
    print({p.name: f"{p.stat().st_size / 1e6:.2f} MB" for p in OUT.iterdir()}, len(rows), "films")


def write_fixtures(maker: Recommender, teller: Teller, wall: Wall, rows: np.ndarray) -> None:
    ids = set(maker.films.index[rows])
    answers = visitors("tune", pd.Series(maker.films.rated, maker.films.index), 24, seed=3)
    answers = answers[answers.movie_id.isin(ids)]
    users, cases = answers.user_id.unique(), []
    wishes = [{}, {"moods": ["funny"]}, {"no_tears": True, "minutes": 125}, {"avoid": ["gore", "suicide"], "genres": ["Drama"]}, {"happy": True, "language": "english"}, {"not_genres": ["Horror"], "stars": 3.8, "easy": True}]
    for i in range(0, len(users)):
        group = users[i:i + 1] if i % 3 == 0 else users[[i, i - 1]]
        some = pd.concat([answers[answers.user_id == u].assign(user_id=k) for k, u in enumerate(group)])
        _, chance = maker.probabilities(some)
        answered = [maker.films.rows(some.movie_id[some.user_id == k]) for k in range(len(group))]
        blocked = np.union1d(np.concatenate(answered), np.flatnonzero(maker.sequels.too_early(answered)))
        picks = maker.pick_three(chance.prod(axis=0), blocked, len(group))
        loved = [maker.films.rows(some.movie_id[(some.user_id == k) & (some.rating >= 4)]) for k in range(len(group))]
        told, wish = teller.tell(loved, chance, picks[0]), wishes[i % len(wishes)]
        some_rows = rows[:: len(rows) // 40]
        cases.append({"people": [{str(m): ("loved" if r >= 4 else "disliked") for m, r in zip(p.movie_id, p.rating)} for _, p in some.groupby("user_id")],
                      "chance": [[round(float(c), 5) for c in honest(chance[k, some_rows], maker.films.rated[some_rows])] for k in range(len(group))],
                      "films": maker.films.index[some_rows].tolist(), "picks": maker.films.index[picks].tolist(), "kind": told.kind, "traits": told.traits,
                      "warned": told.warning is not None, "wishes": wish, "count": maker.count(blocked, False, 1970, wish)})
    near = {str(m): wall.near(m)[:10] for m in (2571, 1, 356, 593)}
    (FIXTURES / "python.json").write_text(json.dumps({"cases": cases, "near": near, "nearLimit": NEAR}))


if __name__ == "__main__":
    main()
