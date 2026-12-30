"""The few sentences above a recommendation. Each one states something counted from the answers; nothing fits everybody."""

import hashlib
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import binom

import baselines as bl
import evaluate as ev
from recommend import DOUBT, Recommender
from train_ease import OUT
from traits import NAMES, TRAITS, TraitFinder, film_traits

GENRES = {"Comedy": "komedi", "Drama": "dram", "Romance": "romantik film", "Thriller": "gerilim", "Action": "aksiyon", "Sci-Fi": "bilim kurgu",
          "Crime": "suç filmi", "Horror": "korku", "Adventure": "macera", "Fantasy": "fantastik film", "Mystery": "gizem filmi", "Animation": "animasyon",
          "Children": "aile filmi", "War": "savaş filmi", "Musical": "müzikal", "Documentary": "belgesel", "Western": "western", "Film-Noir": "kara film"}
REFERENCE = OUT / "insight_reference.npz"     # made by build_insight_reference.py
GAP, LONG = 0.2, 150
ERA_GAP, OLD, NEW = 14, 1995, 2010   # years between the middle films of two people; what counts as old and new
FAMOUS, HIDDEN = 30_000, 8_000


@dataclass
class Insight:
    kind: str
    you: str                              # about the couple or the person
    film: str | None = None               # why this film, only when it is true for it
    warning: str | None = None
    traits: list[str] = field(default_factory=list)


def share_in_words(share: float) -> str:
    """0.34 -> 'her 3 filmden biri'"""
    return "yarısından fazlası" if share > 0.55 else f"her {max(round(1 / max(share, 0.01)), 2)} filmden biri"


class Teller:
    def __init__(self, maker: Recommender):
        reference = np.load(REFERENCE)
        self.maker, self.finder = maker, TraitFinder(film_traits(maker.films.index), reference["usual"])
        genres = maker.movies.genres
        self.genre = np.column_stack([[g is not None and name in g for g in genres] for name in GENRES])
        self.usual_genre = self.genre.T @ reference["picked"]
        labels = pd.read_parquet(ev.P / "labels.parquet")
        # Three viewers called even The Matrix slow, so for slowness only the checked label counts.
        slow = (labels.question == "pace") & (labels.label == "slow") & labels.own
        self.labelled = {"slow": set(labels[slow].movie_id), "tearful": set(labels[(labels.question == "tearful") & (labels.label == "yes")].movie_id)}
        self.typical, self.closeness_cuts = reference["typical"], reference["cuts"]

    @staticmethod
    def correlate(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        a, b = a - a.mean(-1, keepdims=True), b - b.mean(-1, keepdims=True)
        return (a * b).sum(-1) / np.sqrt((a * a).sum(-1) * (b * b).sum(-1))

    def closeness(self, chance: np.ndarray) -> float:
        taste = bl.logit(np.clip(chance, 1e-6, 1 - 1e-6)) - self.typical
        # Only films on offer: a film nobody rated gets the same extreme number from everyone and would make all couples look alike.
        taste = taste[:, self.maker.worth_offering]
        return float(self.correlate(taste[0], taste[1]))

    def main_genre(self, loved: np.ndarray) -> str | None:
        count = self.genre[loved].sum(0)
        luck = binom.sf(count - 1, max(len(loved), 1), self.usual_genre)
        best = int(np.argmin(luck))
        return list(GENRES.values())[best] if luck[best] < 0.03 and count[best] >= 3 else None

    def tell(self, loved: list[np.ndarray], chance: np.ndarray, film: int) -> Insight:
        """loved: film rows per person; chance: people x films; film: the recommended row."""
        choose = self.chooser(loved, film)
        chance = self.without_doubt(chance)
        result = self.about_one(loved[0], film, choose) if len(loved) == 1 else self.about_two(loved, chance, film, choose)
        result.warning = self.warn(chance[:, film], film)
        return result

    def without_doubt(self, chance: np.ndarray) -> np.ndarray:
        """Ranking uses cautious chances; anything we say out loud uses the honest ones."""
        return 1 / (1 + np.exp(-(bl.logit(np.clip(chance, 1e-6, 1 - 1e-6)) + DOUBT / np.sqrt(np.maximum(self.maker.films.rated, 1)))))

    @staticmethod
    def chooser(loved: list[np.ndarray], film: int):
        """The same answers always give the same wording, different answers vary it."""
        seed = hashlib.sha256(repr(([sorted(map(int, l)) for l in loved], int(film))).encode()).digest()[0]
        return lambda options: options[seed % len(options)]

    def link(self, name: str, film: int) -> str | None:
        return TRAITS[name].says if self.finder.has[film, NAMES.index(name)] else None

    def pick_trait(self, names: list[str], film: int) -> str:
        """Among the clear traits, prefer one the recommended film can answer."""
        clear = [n for n in names if not TRAITS[n].plain] or names
        return next((n for n in clear[:3] if self.link(n, film)), clear[0])

    def about_two(self, loved, chance, film, choose) -> Insight:
        common = len(np.intersect1d(*loved))
        shared = self.finder.shared(*loved)
        genres = [self.main_genre(l) for l in loved]
        differ = None not in genres and genres[0] != genres[1]
        closeness = self.closeness(chance)
        if shared:
            name = self.pick_trait(shared, film)
            what, i = TRAITS[name].films, NAMES.index(name)
            both = np.concatenate(loved)
            mine, others = share_in_words(self.finder.has[both, i].mean()), share_in_words(self.finder.usual[i])
            numbers = f"Sizin seçtiklerinizde {mine} böyle, başkalarının sevdiklerinde {others}." if mine != others and "yarısından" not in mine else None
            options = [f"İkinizi buluşturan şey: {what} filmler."]
            if differ:
                options = [f"Biriniz daha çok {genres[0]} seçmiş, diğeriniz {genres[1]}. Ama ikiniz de {what} filmlerde buluşuyorsunuz.",
                           f"Bir taraf {genres[0]}, bir taraf {genres[1]}. İkisinin altında aynı şey var: {what} filmler."]
            elif common == 0:
                options = [f"Tek bir ortak filminiz yok. Ama ikiniz de {what} filmler seçmişsiniz.",
                           f"Listelerinizde aynı film hiç yok, aynı huy var: {what} filmler."]
            elif common >= 2:
                options = [f"{common} ortak filminiz var ama asıl ortak noktanız başka: {what} filmler."]
            if numbers:
                options.append(f"İkiniz de {what} filmlere düşkünsünüz. {numbers}")
            return Insight("shared", choose(options), self.link(name, film), traits=[name])
        own = [self.finder.own(l) for l in loved]
        bridge = [(a, b) for a in own[0] for b in own[1] if a != b and self.link(a, film) and self.link(b, film)]
        if bridge:
            a, b = bridge[0]
            return Insight("bridge", choose([f"Biriniz {TRAITS[a].films} filmleri seviyor, diğeriniz {TRAITS[b].films} filmleri.",
                                             f"Bir yanda {TRAITS[a].films} filmler, bir yanda {TRAITS[b].films} filmler."]),
                           choose(["Bu film ikisini birden yapıyor.", "Az film ikisini birden yapar, bu yapıyor."]), traits=[a, b])
        fact = self.years(loved, film, choose) or self.fame(loved, choose)
        two = own[0] and own[1] and own[0][0] != own[1][0]
        if two:
            a, b = own[0][0], own[1][0]
            return Insight("two_tastes", choose([f"Biriniz {TRAITS[a].films} filmlerin peşinde, diğeriniz {TRAITS[b].films} filmlerin.",
                                                 f"Bir yanda {TRAITS[a].films} filmler, bir yanda {TRAITS[b].films} filmler. Bu akşam ortada buluşun."]),
                           next((f"Bu akşam terazi {TRAITS[t].films} filmlerden yana." for t in (a, b) if self.link(t, film)), None), traits=[a, b])
        if fact:
            return fact
        # No counts such as "212 films suit you both" here: with only loved films as answers the chances come out far too high.
        if closeness >= self.closeness_cuts[1]:
            return Insight("alike", choose(["Zevkleriniz, rastgele eşlediğimiz on çiftin dokuzundan daha yakın. Kumandayı kimin tuttuğu fark etmez.",
                                            "Film konusunda neredeyse aynı kişisiniz. Kavga edecekseniz başka konu bulun."]))
        one = own[0] or own[1]
        if one:
            what = TRAITS[one[0]].films
            return Insight("one_clear", choose([f"Birinizin zevki çok belli: {what} filmler. Diğeriniz her telden çalıyor.",
                                                f"Biriniz {what} filmlerin peşinde, diğerinizin ne seçeceği belli olmaz."]),
                           f"Bu akşam terazi {what} filmlerden yana." if self.link(one[0], film) else None, traits=[one[0]])
        if differ:
            both = all(self.genre[film, list(GENRES.values()).index(g)] for g in genres)
            return Insight("genres", choose([f"Biriniz {genres[0]}, diğeriniz {genres[1]} seçmiş. İkinizi de küstürmeyecek bir film aradık.",
                                             f"{genres[0].capitalize()} ile {genres[1]} arasında bir yer aradık."]), "Bu film ikisinden de biraz taşıyor." if both else None)
        if genres[0] and genres[0] == genres[1]:
            return Insight("same_genre", choose([f"İkinizin de gönlü {genres[0]} tarafında. Şanslısınız, bu her çifte nasip olmaz.",
                                                 f"Tür kavganız yok: ikiniz de {genres[0]} demişsiniz."]))
        if closeness <= self.closeness_cuts[0]:
            return Insight("far", choose(["Zevkleriniz, rastgele eşlediğimiz on çiftin sekizinden daha uzak. Yine de aynı koltuktasınız.",
                                          "Film konusunda zıt kutuplarsınız. İkinizin de seveceği filmi bulmak bizim işimiz."]))
        return Insight("plain", choose(["Listeleriniz tek bir kalıba sığmıyor. İkinizin de seveceği filmi aradık.",
                                        "İkiniz de her telden seçmişsiniz."]))

    def years(self, loved, film, choose) -> Insight | None:
        middle = [np.median(self.maker.year[l]) for l in loved if len(l) >= 5]
        if len(middle) < 2:
            return None
        year = int(self.maker.year[film])
        if abs(middle[0] - middle[1]) >= ERA_GAP:
            between = min(middle) < year < max(middle)
            return Insight("years", choose([f"Aranızda film olarak {int(abs(middle[0] - middle[1]))} yıl var: birinizin seçtikleri çok daha eski.",
                                            f"Biriniz {min(middle):.0f} civarında kalmış, diğeriniz {max(middle):.0f} civarında."]), f"Bu film tam arada: {year}." if between else None)
        every = self.maker.year[np.concatenate(loved)]
        if (every >= NEW).mean() > 0.8 and year < 2000:
            return Insight("years", "İkiniz de hep yeni filmleri seçmişsiniz.", f"Bu akşam {year} yılına bir istisna yapın.")
        if (every < OLD).mean() > 0.8 and year < OLD:
            return Insight("years", f"İkiniz de eski filmcisiniz: seçtiklerinizin çoğu {OLD} öncesinden.", "Bu da öyle.")
        return None

    def fame(self, loved, choose) -> Insight | None:
        middle = [np.median(self.maker.films.rated[l]) for l in loved if len(l) >= 5]
        if len(middle) < 2:
            return None
        if min(middle) < HIDDEN and max(middle) > FAMOUS:
            return Insight("fame", choose(["Biriniz herkesin bildiği filmleri seçmiş, diğeriniz kimseye anlatamadıklarını.",
                                           "Biriniz gişenin, diğeriniz kıyıda köşede kalmış filmlerin peşinde."]))
        if max(middle) < HIDDEN:
            return Insight("fame", "İkiniz de herkesin bilmediği filmleri seçmişsiniz. Size kolay film beğendirmek zor.")
        return None

    def about_one(self, loved, film, choose) -> Insight:
        own = self.finder.own(loved)
        if own:
            name = self.pick_trait(own, film)
            count = int(self.finder.has[loved, NAMES.index(name)].sum())
            what = TRAITS[name].films
            return Insight("own", choose([f"Seçtiğin {len(loved)} filmin {count} tanesinin ortak yanı var: {what} filmler.",
                                          f"Fark ettin mi, {what} filmlere düşkünsün. Seçtiklerinin {count} tanesi böyle."]), self.link(name, film), traits=[name])
        genre = self.main_genre(loved)
        if genre:
            return Insight("genre", f"Gönlün {genre} tarafında, bunu saklayamamışsın.")
        return Insight("plain", "Tek bir türe sığmıyorsun, seçtiklerin her yerden.")

    def warn(self, chance: np.ndarray, film: int) -> str | None:
        movie = int(self.maker.films.index[film])
        minutes = self.maker.minutes[film]
        if len(chance) == 2 and abs(chance[0] - chance[1]) >= GAP:
            return "Dürüst olalım: biriniz bunu diğerinden daha çok sevecek."
        if minutes >= LONG:
            return f"Uzun film: {int(minutes // 60)} saat {int(minutes % 60)} dakika. Erken başlayın." if len(chance) == 2 else f"Uzun film: {int(minutes // 60)} saat {int(minutes % 60)} dakika."
        if movie in self.labelled["slow"]:
            return "Ağır akıyor. Yorgunsanız ikinci filme geçin." if len(chance) == 2 else "Ağır akıyor. Yorgunsan ikinci filme geç."
        return "Ağlatabilir, haberiniz olsun." if movie in self.labelled["tearful"] and len(chance) == 2 else "Ağlatabilir, haberin olsun." if movie in self.labelled["tearful"] else None
