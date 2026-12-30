"""What the film wall needs: films close to a chosen one, and a short portrait of someone's taste in Turkish."""

import numpy as np
import pandas as pd

import evaluate as ev
from recommend import Recommender

NEAR, MIN_FAME = 40, 6_000
# Only words that describe how a film feels. "Classic" or "boring" would judge it instead.
MOODS = {
    "atmospheric": "atmosferik", "surreal": "gerçeküstü", "twist ending": "sonu şaşırtan", "plot twist": "sonu şaşırtan",
    "dark comedy": "kara mizahlı", "black comedy": "kara mizahlı", "thought-provoking": "düşündüren", "dystopia": "distopik",
    "quirky": "tuhaf ve sevimli", "stylized": "stilize", "time travel": "zamanla oynayan", "dark": "karanlık",
    "coming of age": "büyüme hikâyeli", "friendship": "dostluk dolu", "psychological": "psikolojik", "psychology": "psikolojik",
    "disturbing": "rahatsız edici", "superhero": "süper kahramanlı", "space": "uzayda geçen", "based on a true story": "gerçek hikâyeli",
    "true story": "gerçek hikâyeli", "satire": "hicivli", "mindfuck": "zihin büken", "bittersweet": "buruk", "tense": "gergin",
    "dreamlike": "rüya gibi", "survival": "hayatta kalma mücadeleli", "inspirational": "ilham veren", "emotional": "duygusal",
    "philosophical": "felsefi", "witty": "zekice esprili", "slow": "ağır ağır ilerleyen", "nonlinear": "zamanı karışık anlatan",
    "visually stunning": "görsel şölen sunan", "touching": "dokunaklı", "epic": "destansı", "heist": "soygunlu", "loneliness": "yalnızlığa dair",
    "cyberpunk": "siberpunk", "heartwarming": "iç ısıtan", "clever": "zekice kurulmuş", "creepy": "ürkütücü", "revenge": "intikamlı",
    "magic": "büyülü", "fast paced": "hızlı tempolu", "feel-good": "keyif veren", "romantic": "romantik", "whimsical": "masalsı",
    "hilarious": "kahkahalık", "family": "aile sıcaklığında", "martial arts": "dövüş sanatlı", "christmas": "yılbaşı havalı",
}


class Wall:
    def __init__(self, maker: Recommender):
        self.maker = maker
        self.shown = maker.allowed & (maker.films.rated >= MIN_FAME)
        tags = pd.read_parquet(ev.P / "tags.parquet", columns=["user_id", "movie_id", "tag"])
        tags = tags[tags.user_id % 10 > 1]
        tags["mood"] = tags.tag.str.strip().str.lower().map(MOODS)
        said = tags.dropna(subset="mood").drop_duplicates(["user_id", "movie_id", "mood"])
        counts = said.groupby(["movie_id", "mood"]).size().unstack(fill_value=0)
        share = counts.div(counts.sum(axis=1) + 20, axis=0)
        self.moods = share / share.mean()

    def near(self, movie_id: int) -> list[int]:
        """Films with similar labels, famous enough to be recognised."""
        row = self.maker.films.rows([movie_id])[0]
        tags = self.maker.films.vectors["tags"]
        closeness = (tags @ tags[row].T).toarray().ravel()
        # People can only light films they have seen, so fame counts next to closeness.
        closeness *= np.log(self.maker.films.rated / 1_000 + 1)
        closeness[~self.shown] = -1
        closeness[row] = -1
        return [int(self.maker.films.index[r]) for r in np.argsort(-closeness)[:NEAR]]

    def portrait(self, movie_ids: list[int], words: int = 3) -> list[str]:
        """Moods these films share more than films in general. The square root keeps one film from deciding alone."""
        known = self.moods.reindex(movie_ids).dropna()
        if known.empty:
            return []
        strength = np.sqrt(known).mean()
        return strength.nlargest(words).index.tolist()
