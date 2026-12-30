"""Recommend from the whole catalogue: used by the try-it page and by the variety check."""

import pickle

import numpy as np
import pandas as pd
from scipy import sparse

import baselines as bl
import ease
import evaluate as ev
import page_taste
import tastenet as tn
from crowd import SAMPLE, STAR_SAMPLE, Crowd
from filters import Filters
from run_tastenet import COLUMNS, NetTaste
from sequels import Sequels
from train_ease import KIND, OUT

NET = "average12k"  # attention was no better in two training runs (compare_tastenets.py)
BUNDLE = OUT / f"taste_{NET}_10.pkl"
MODEL = "ease+tags+net"
NOT_A_FILM = ("series", "episode", "special", "video album", "program", "show", "short", "pilot", "video work", "stand-up",
              "television play", "season", "music video")
SIMILARITY_PENALTY = 0.3
# Leaving weaker films out costs no measurable accuracy (compare_catalogues.py) and makes the model far smaller.
MIN_LIKE_RATE, MIN_RATINGS, TOP_OF_GENRE = 0.5, 100, 0.4
DEFAULT_SINCE, SINCE_CHOICES = 1970, (0, 1970, 1980, 1990, 2000, 2010)
EXPLORE_LIMIT = 10_000  # "a lesser-known film" has fewer ratings than this
PRICES = OUT / "crowd_prices_page.parquet"  # made by build_variety.py
LEVEL_PRICES = OUT / "crowd_prices_levels.parquet"  # made by build_level_prices.py
# The site shows three films at once: one everybody knows, one less known, one discovery (check_three.py).
LEVELS = ((20_000, np.inf), (5_000, 20_000), (0, 5_000))
MIN_LEVEL = 15  # with fewer films than this a level would show everybody the same one
ANY_LEVEL = -1
LEVEL_MARGIN = 0.3  # how much log chance variety may cost at most; chosen in check_balance.py
STAR_PRICES = OUT / "crowd_prices.parquet"  # for the older model, which hears star ratings
# Little-known films are rated by people who sought them out, so they look loved by everyone. Without this
# doubt the network offers films nobody has heard of (compare_catalogue_ranking.py).
DOUBT = 40


def honest(chance: np.ndarray, rated: np.ndarray) -> np.ndarray:
    """The chance to tell people. Doubt is only for ranking; with it the numbers come out too low."""
    return 1 / (1 + np.exp(-(bl.logit(np.clip(chance, 1e-6, 1 - 1e-6)) + DOUBT / np.sqrt(rated))))


def with_doubt(chance: np.ndarray, rated: np.ndarray) -> np.ndarray:
    """Lower the chance of films with few ratings: a lot at 100 ratings, hardly at 20,000."""
    return 1 / (1 + np.exp(-(bl.logit(chance) - DOUBT / np.sqrt(np.maximum(rated, 1)))))


def load_taste() -> NetTaste:
    """Fitting takes half a minute, so the result is kept. Delete the file after retraining EASE or the network."""
    if BUNDLE.exists():
        taste = pickle.loads(BUNDLE.read_bytes())
    else:
        train = pd.read_parquet(ev.SPLIT / "train.parquet")
        taste = NetTaste(train, bl.load_films(train), ev.MAIN_ANSWERS, tn.load(OUT / f"tastenet_{NET}.pt"))
        taste.weights = None
        BUNDLE.write_bytes(pickle.dumps(taste))
    taste.weights = np.load(OUT / "ease_weights.npy", mmap_mode="r")
    return taste


def is_film(types: pd.DataFrame) -> pd.Series:
    """Leave out series, specials and shorts. 'film series' and unknown titles stay."""
    label = types.typeLabel.fillna("film").str.replace("film series", "film").str.lower()
    return ~label.str.contains("|".join(NOT_A_FILM)).groupby(types.movie_id).any()


class Recommender:
    def __init__(self, page: bool = False):
        """page: answers are taps on loved films, as on the site. Otherwise they are star ratings, as in stages 4 to 8."""
        self.taste = page_taste.load() if page else load_taste()
        self.model, self.kind = (page_taste.MODEL, page_taste.PageTaste.kind) if page else (MODEL, KIND)
        self.films = self.taste.films
        self.movies = pd.read_parquet(ev.P / "movies.parquet").set_index("movie_id").loc[self.films.index]
        split = pd.read_parquet(ev.SPLIT / "films.parquet").set_index("movie_id").loc[self.films.index]
        film = is_film(pd.read_parquet(ev.P / "title_types.parquet")).loc[self.films.index]
        # Almost every title without a year in MovieLens is a series, such as Black Mirror.
        self.sequels = Sequels(self.films.index)
        self.allowed = (~split.is_new & film & self.movies.year.notna()).to_numpy()
        self.quality = self.films.quality(np.arange(len(self.films.index)))
        self.year = self.movies.year.fillna(0).to_numpy()
        known = self.allowed & (self.films.rated >= MIN_RATINGS)
        times = pd.read_parquet(ev.P / "runtimes.parquet").set_index("movie_id").minutes
        self.minutes = times.reindex(self.films.index).to_numpy()
        prices, sample = (PRICES, SAMPLE) if page else (STAR_PRICES, STAR_SAMPLE)
        self.prices = pd.read_parquet(prices) if prices.exists() else None
        self.filters = Filters(self.films.index, self.movies.genres, self.year, self.minutes)
        self.crowd = Crowd(sample) if sample.exists() else None
        self.worth_offering = known & ((self.quality >= bl.logit(MIN_LIKE_RATE) - 1e-9) | self.good_for_its_genre(known))

    def good_for_its_genre(self, known: np.ndarray) -> np.ndarray:
        """Horror and comedy get lower ratings overall; one bar for all left only 74 horror films."""
        quality = pd.Series(self.quality[known], self.films.index[known])
        genres = self.movies.genres[known].explode().dropna()
        rank = quality.loc[genres.index].groupby(genres.to_numpy()).rank(pct=True, ascending=False)
        return (rank <= TOP_OF_GENRE).groupby(level=0).any().reindex(self.films.index, fill_value=False).to_numpy()

    def probabilities(self, answers: pd.DataFrame) -> tuple[pd.Index, np.ndarray]:
        """Cautious chance of liking, one row per person and one column per film."""
        people = bl.describe(answers, self.films)
        used = self.taste.columns[self.model]
        parts = {"quality": self.quality[None, :], "leniency": people.leniency[:, None],
                 "tags": (people.profiles["tags"] @ self.films.vectors["tags"].T).toarray(),
                 "net": tn.score_all(self.taste.net, answers, self.films)}
        if "ease" in used:
            _, x = ease.encode(answers, self.films, self.kind, self.taste.means)
            parts["ease"] = (x @ self.taste.weights) / self.taste.scale
        model = self.taste.models[self.model]
        z = model.intercept_[0] + sum(c * parts[name] for c, name in zip(model.coef_[0], used))
        return people.index, with_doubt(1 / (1 + np.exp(-z)), self.films.rated)

    def reasons(self, answers: pd.DataFrame, row: int, top: int = 2) -> list[int]:
        """The liked films that push this recommendation up the most."""
        _, x = ease.encode(answers, self.films, self.kind, self.taste.means)
        rows = self.films.rows(answers.movie_id)
        push = x.toarray().ravel()[rows] * self.taste.weights[rows, row]
        good = [(p, m) for p, m, r in zip(push, answers.movie_id, answers.rating) if p > 0 and r >= ev.LIKED]
        return [int(m) for _, m in sorted(good, reverse=True)[:top]]

    def on_offer(self, explore: bool = False, since: int = DEFAULT_SINCE) -> np.ndarray:
        return self.worth_offering & (self.year >= since) & (self.films.rated < (EXPLORE_LIMIT if explore else np.inf))

    def price(self, n_people: int, explore: bool, since: int) -> np.ndarray:
        """What a film pays for being everybody's favourite, so that no film comes first for more than 1 in 20."""
        result = np.zeros(len(self.films.index))
        if self.prices is not None:
            nearest = max((s for s in SINCE_CHOICES if s <= since), default=0)
            p = self.prices
            p = p[(p.n_people == n_people) & (p.explore == explore) & (p.since == nearest)]
            result[self.films.rows(p.movie_id)] = p.price
        return result

    def pick(self, chance: np.ndarray, blocked: np.ndarray, k: int, n_people: int, explore: bool = False,
             since: int = DEFAULT_SINCE, wishes: dict | None = None) -> list[int]:
        """Best film first, then films that are both good and unlike the ones already chosen."""
        possible, cost = self.on_offer(explore, since), np.zeros(len(self.films.index))
        filtered = False
        if wishes:
            masks = self.filters.masks(wishes)
            possible, cost = np.all([possible, *masks.values()], axis=0), self.filters.cost(wishes)
            filtered = bool(masks) or cost.any()
        price = self.crowd.price(possible, cost, n_people) if filtered else self.price(n_people, explore, since)
        score = np.where(possible, np.log(chance) - cost - price, -np.inf)
        score[blocked] = -np.inf
        tags, chosen = self.films.vectors["tags"], []
        closest = np.zeros(len(score))
        for _ in range(k):
            best = int(np.argmax(score - SIMILARITY_PENALTY * closest))
            if score[best] == -np.inf:
                break
            chosen.append(best)
            score[best] = -np.inf
            closest = np.maximum(closest, (tags @ tags[best].T).toarray().ravel())
        return chosen

    def levels(self, possible: np.ndarray) -> list[np.ndarray]:
        """The films each place would rather choose from; empty when a level is too small to be varied."""
        inside = [possible & (self.films.rated >= low) & (self.films.rated < high) for low, high in LEVELS]
        return [some if some.sum() >= MIN_LEVEL else np.zeros_like(possible) for some in inside]

    def pick_three(self, chance: np.ndarray, blocked: np.ndarray, n_people: int, since: int = DEFAULT_SINCE) -> list[int]:
        """Each place has a level of fame, but takes a film from it only when the model trusts that film almost as much as its best one."""
        table = pd.read_parquet(LEVEL_PRICES)
        nearest = max((s for s in SINCE_CHOICES if s <= since), default=0)
        table = table[(table.n_people == n_people) & (table.since == nearest)]
        possible = self.on_offer(False, since)
        prices = {}
        for level in (ANY_LEVEL, 0, 1, 2):
            p = table[table.level == level]
            prices[level] = np.zeros(len(possible))
            prices[level][self.films.rows(p.movie_id)] = p.price
        free, tags, chosen, closest, score = possible.copy(), self.films.vectors["tags"], [], np.zeros(len(possible)), np.log(chance)
        free[blocked] = False
        for level, inside in enumerate(self.levels(possible)):
            if not free.any():
                break
            base = np.where(free, score - SIMILARITY_PENALTY * closest, -np.inf)
            best = int(np.argmax(base - prices[ANY_LEVEL]))
            if (inside & free).any():
                other = int(np.argmax(np.where(inside, base - prices[level], -np.inf)))
                best = other if score[other] >= score[best] - LEVEL_MARGIN else best
            chosen.append(best)
            free[best] = False
            closest = np.maximum(closest, (tags @ tags[best].T).toarray().ravel())
        return chosen

    def count(self, blocked: np.ndarray, explore: bool, since: int, wishes: dict) -> dict:
        """How many films are left, and how many there would be without each single wish."""
        free = np.ones(len(self.films.index), bool)
        free[blocked] = False
        masks = self.filters.masks(wishes) | {"explore": self.on_offer(explore, 0), "since": self.year >= since}
        base = free & self.worth_offering
        without = {name: int((base & np.all([m for other, m in masks.items() if other != name], axis=0)).sum()) for name in masks}
        left = int((base & np.all(list(masks.values()), axis=0)).sum())
        return {"left": left, "without": {name: n for name, n in without.items() if n > left}}
