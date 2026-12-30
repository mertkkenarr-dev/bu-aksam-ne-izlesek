"""What films share beyond their genre: which film has which trait, and which traits a person clearly picks more than others."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import binom

import evaluate as ev

MIN_PEOPLE, MIN_SHARE = 3, 0.15  # a tag counts when this many viewers, and this share of the film's taggers, wrote it
# Chosen on held-out training people so that shuffled tastes rarely earn a trait: 8% for one person, 2% for two.
MIN_FILMS, MIN_LIFT, MAX_LUCK_ALONE, MAX_LUCK, MAX_LUCK_TOGETHER = 3, 1.6, 0.01, 0.10, 0.002


@dataclass(frozen=True)
class Trait:
    films: str                 # fits before "filmler": "ikiniz de ... filmler seçmişsiniz"
    tags: tuple[str, ...]
    says: str | None = None    # one sentence about a film that has it; None when it would spoil the film
    plain: bool = False        # little more than a genre: only used when nothing better is there


TRAITS = {
    "twist": Trait("sonu ters köşe yapan", ("twist ending", "plot twist", "surprise ending", "twists & turns", "twist")),
    "mind": Trait("zihin yoran", ("mindfuck", "complicated", "philosophical", "cerebral", "psychological"), "Bu da bitince üstüne konuşulacak bir film."),
    "nonlinear": Trait("hikâyeyi düz sırayla anlatmayan", ("nonlinear", "non-linear", "multiple storylines", "nonlinear storyline"), "Bu da parçaları size birleştiriyor."),
    "time": Trait("zamanla oynayan", ("time travel", "time loop", "alternate reality"), "Bu da zamanla oynuyor."),
    "dream": Trait("rüya gibi, gerçeküstü", ("surreal", "dreamlike", "surrealism", "hallucinatory"), "Bu da rüya ile gerçeğin arasında."),
    "dark_laugh": Trait("karanlık şeylere güldüren", ("dark comedy", "black comedy", "dark humor"), "Bu da gülünmeyecek yerde güldürüyor."),
    "quirky": Trait("tuhaf ama sevimli", ("quirky", "whimsical", "offbeat"), "Bu da öyle: biraz tuhaf, çok sevimli."),
    "satire": Trait("bir şeylerle ince ince dalga geçen", ("satire", "satirical", "parody"), "Bu da kimseyi es geçmeden dalga geçiyor."),
    "world_broken": Trait("düzeni bozulmuş dünyalarda geçen", ("dystopia", "post-apocalyptic", "apocalypse", "totalitarian"), "Bu da öyle bir dünyada geçiyor."),
    "machine": Trait("insanla makineyi karşı karşıya getiren", ("artificial intelligence", "robots", "cyberpunk", "virtual reality"), "Bunda da makineler işin içinde."),
    "space": Trait("uzayda geçen", ("space", "space travel", "space opera"), "Bu da sizi uzaya götürüyor.", True),
    "hero": Trait("süper kahramanlı", ("superhero", "comic book", "super hero"), "Bunda da bir kahraman var.", True),
    "true": Trait("gerçek hikâyelerden çıkan", ("based on a true story", "true story"), "Bu da gerçekten yaşanmış bir hikâyeden."),
    "growing": Trait("büyümeyi anlatan", ("coming of age", "coming-of-age"), "Bu da bir büyüme hikâyesi."),
    "friends": Trait("dostluğu merkeze koyan", ("friendship",), "Bunun da kalbinde bir dostluk var."),
    "revenge": Trait("intikam peşindeki insanları anlatan", ("revenge", "vengeance"), "Bunda da kapanmamış bir hesap var."),
    "heist": Trait("kusursuz soygun planları olan", ("heist", "caper", "robbery"), "Bunda da bir soygun planı var."),
    "mob": Trait("suç dünyasının içinden anlatılan", ("mafia", "organized crime", "gangsters", "gangster"), "Bu da o dünyanın içinden.", True),
    "killer": Trait("bir katilin izini süren", ("serial killer",), "Bunda da bir katilin izi var."),
    "spy": Trait("casuslarla dolu", ("espionage", "spy", "spies", "undercover cop"), "Bunda da kimin kime çalıştığı belli değil."),
    "alone": Trait("yalnızlığı anlatan", ("loneliness", "isolation", "melancholic", "melancholy"), "Bunun da merkezinde yalnız biri var."),
    "bittersweet": Trait("hem gülümsetip hem burkan", ("bittersweet",), "Bu da ikisini birden yapıyor."),
    "warm": Trait("insanın içini ısıtan", ("heartwarming", "feel-good", "feel good movie"), "Bu da içinizi ısıtacak türden."),
    "atmosphere": Trait("havası hikâyesinden önce gelen", ("atmospheric",), "Bunun da havası ilk dakikadan içine alıyor."),
    "eye": Trait("her karesi tablo gibi duran", ("visually stunning", "beautiful cinematography", "visually appealing"), "Bunu da büyük ekranda izleyin."),
    "survive": Trait("hayatta kalma mücadelesi anlatan", ("survival",), "Bunda da mesele hayatta kalmak."),
    "magic": Trait("içinde sihir olan", ("magic", "fairy tale", "wizards"), "Bunda da biraz sihir var."),
    "creepy": Trait("ürpertip ekrana bakmayı zorlaştıran", ("creepy", "scary"), "Bu da ışıkları açık bırakacak türden."),
    "epic": Trait("destan gibi büyük", ("epic", "historical epic"), "Bu da büyük bir hikâye."),
    "witty": Trait("lafı gediğine koyan", ("witty", "great dialogue", "dialogue", "witty dialogue"), "Bunda da diyaloglar keyifli."),
    "fight": Trait("dövüş sahneleriyle akılda kalan", ("martial arts", "kung fu", "samurai"), "Bunda da iyi dövüşülüyor.", True),
    "war": Trait("savaşın ortasında geçen", ("world war ii", "war", "vietnam war"), "Bu da savaşın ortasında geçiyor.", True),
    "court": Trait("mahkeme ve adalet peşinde koşan", ("courtroom", "courtroom drama", "justice", "corruption"), "Bunda da adalet kolay gelmiyor."),
    "music": Trait("müziği başrole koyan", ("music", "great soundtrack", "musicians"), "Bunun da müzikleri aklınızda kalacak."),
}
NAMES = list(TRAITS)


def film_traits(index: pd.Index) -> np.ndarray:
    """One row per film, one column per trait. Tags of judged people are never read."""
    tags = pd.read_parquet(ev.P / "tags.parquet", columns=["user_id", "movie_id", "tag"])
    tags = tags[(tags.user_id % 10 > 1) & tags.movie_id.isin(index)]
    taggers = tags.groupby("movie_id").user_id.nunique().reindex(index, fill_value=0).to_numpy()
    tags["trait"] = tags.tag.str.strip().str.lower().map({tag: name for name, t in TRAITS.items() for tag in t.tags})
    said = tags.dropna(subset="trait").groupby(["movie_id", "trait"]).user_id.nunique().unstack(fill_value=0)
    said = said.reindex(index=index, columns=NAMES, fill_value=0).to_numpy()
    return said >= np.maximum(MIN_PEOPLE, MIN_SHARE * taggers)[:, None]


@dataclass
class TraitFinder:
    has: np.ndarray      # films x traits
    usual: np.ndarray    # share of each trait among the films people pick on a page like ours

    def evidence(self, loved: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """For each trait: how many loved films have it, how much more than usual, and the odds of that by luck."""
        count = self.has[loved].sum(axis=0)
        lift = count / np.maximum(len(loved) * self.usual, 1e-9)
        return count, lift, binom.sf(count - 1, max(len(loved), 1), self.usual)

    def own(self, loved: np.ndarray) -> list[str]:
        """Traits one person clearly picks more than others do, strongest first."""
        count, lift, luck = self.evidence(loved)
        good = (count >= MIN_FILMS) & (lift >= MIN_LIFT) & (luck <= MAX_LUCK_ALONE)
        return [NAMES[i] for i in self.order(luck) if good[i]]

    def shared(self, loved_a: np.ndarray, loved_b: np.ndarray) -> list[str]:
        """Traits both people clearly pick more than others do, strongest first."""
        (count_a, lift_a, luck_a), (count_b, lift_b, luck_b) = self.evidence(loved_a), self.evidence(loved_b)
        good = (np.minimum(count_a, count_b) >= MIN_FILMS) & (np.minimum(lift_a, lift_b) >= MIN_LIFT)
        good &= (np.maximum(luck_a, luck_b) <= MAX_LUCK) & (luck_a * luck_b <= MAX_LUCK_TOGETHER)
        return [NAMES[i] for i in self.order(luck_a * luck_b) if good[i]]

    @staticmethod
    def order(luck: np.ndarray) -> list[int]:
        plain = np.array([TRAITS[n].plain for n in NAMES])
        return sorted(range(len(NAMES)), key=lambda i: (plain[i], luck[i]))
