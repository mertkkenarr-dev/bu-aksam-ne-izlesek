"""A small network that reads a handful of answers together and predicts which films the person will like."""

import numpy as np
import pandas as pd
import torch
from torch import nn

import evaluate as ev

N_LEVELS = 11  # half stars 1..10; 0 marks an empty slot


class TasteNet(nn.Module):
    """layers=0 replaces attention by a plain average, to see whether attention is worth having."""

    def __init__(self, n_films: int, width: int = 128, layers: int = 2, heads: int = 4, dropout: float = 0.1):
        super().__init__()
        self.settings = {"n_films": n_films, "width": width, "layers": layers, "heads": heads, "dropout": dropout}
        self.film_in, self.level = nn.Embedding(n_films, width), nn.Embedding(N_LEVELS, width)
        self.mix = nn.Sequential(nn.Linear(3 * width, 2 * width), nn.GELU(), nn.Linear(2 * width, width))
        layer = nn.TransformerEncoderLayer(width, heads, 4 * width, dropout, "gelu", batch_first=True, norm_first=True)
        self.attend = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False) if layers else None
        self.person = nn.Sequential(nn.LayerNorm(width), nn.Dropout(dropout), nn.Linear(width, 2 * width), nn.GELU(), nn.Linear(2 * width, width + 1))
        self.film_out, self.film_bias = nn.Embedding(n_films, width), nn.Embedding(n_films, 1)
        for table in (self.film_in, self.level, self.film_out):
            nn.init.normal_(table.weight, std=0.05)
        nn.init.zeros_(self.film_bias.weight)

    def people(self, films: torch.Tensor, levels: torch.Tensor) -> torch.Tensor:
        film, level = self.film_in(films), self.level(levels)
        # The product lets "disliked" flip a film's meaning instead of only shifting it.
        x = self.mix(torch.cat([film, level, film * level], -1))
        empty = levels == 0
        if self.attend is not None:
            x = self.attend(x, src_key_padding_mask=empty)
        shown = (~empty).unsqueeze(-1)
        return self.person((x * shown).sum(1) / shown.sum(1).clamp(min=1))

    def forward(self, films, levels, targets) -> torch.Tensor:
        """Log-odds of a 4+ rating for every target film."""
        person = self.people(films, levels)
        fit = torch.einsum("bd,btd->bt", person[:, :-1], self.film_out(targets))
        return fit + self.film_bias(targets).squeeze(-1) + person[:, -1:]


def pad(answers: pd.DataFrame, films) -> tuple[pd.Index, np.ndarray, np.ndarray]:
    """One row per person, empty slots at the end."""
    who, index = pd.factorize(answers.user_id, sort=True)
    slot = answers.groupby("user_id").cumcount().to_numpy()
    shape = (len(index), slot.max() + 1)
    film, level = np.zeros(shape, np.int64), np.zeros(shape, np.int64)
    film[who, slot] = films.rows(answers.movie_id)
    level[who, slot] = (answers.rating.to_numpy() * 2).round().astype(int)
    return pd.Index(index), film, level


@torch.no_grad()
def score(net: TasteNet, answers: pd.DataFrame, films, user_ids, movie_ids, device: str = "cpu") -> np.ndarray:
    net = net.to(device).eval()
    index, film, level = pad(answers, films)
    people = torch.cat([net.people(torch.tensor(film[i:i + 4096], device=device), torch.tensor(level[i:i + 4096], device=device)).cpu()
                        for i in range(0, len(index), 4096)]).numpy()
    out, bias = net.film_out.weight.cpu().numpy(), net.film_bias.weight.cpu().numpy().ravel()
    who, rows = index.get_indexer(user_ids), films.rows(movie_ids)
    if (who < 0).any():
        raise KeyError("person without answers")
    parts = [np.einsum("ij,ij->i", people[who[i:i + 200_000], :-1], out[rows[i:i + 200_000]]) for i in range(0, len(who), 200_000)]
    return np.concatenate(parts) + bias[rows] + people[who, -1]


@torch.no_grad()
def score_all(net: TasteNet, answers: pd.DataFrame, films) -> np.ndarray:
    """One row per person (sorted by user_id), one column per film."""
    _, film, level = pad(answers, films)
    people = net.eval().people(torch.tensor(film), torch.tensor(level))
    return (people[:, :-1] @ net.film_out.weight.T + net.film_bias.weight.T + people[:, -1:]).numpy()


def save(net: TasteNet, path) -> None:
    torch.save({"settings": net.settings, "weights": {k: v.half().cpu() for k, v in net.state_dict().items()}}, path)


def load(path) -> TasteNet:
    data = torch.load(path, weights_only=True)
    net = TasteNet(**data["settings"])
    net.load_state_dict({k: v.float() for k, v in data["weights"].items()})
    return net.eval()


class Batches:
    """Replays the visitor situation: 5 to 20 answers shown, up to 64 other ratings to predict."""

    MAX_SHOWN, TARGETS, FEWEST = 20, 64, 5

    def __init__(self, train: pd.DataFrame, films, device: str, seed: int = 0):
        self.rng, self.device = np.random.default_rng(seed), device
        who, _ = pd.factorize(train.user_id)
        order = np.argsort(who, kind="stable")
        self.who = who[order]
        self.film = films.rows(train.movie_id)[order].astype(np.int32)
        self.level = (train.rating.to_numpy() * 2).round().astype(np.int8)[order]
        self.size = np.bincount(self.who)
        self.start = np.concatenate([[0], np.cumsum(self.size)[:-1]])
        self.shuffle()

    def shuffle(self) -> None:
        # People stay in place, their ratings are reordered; any stretch is then a random sample.
        order = np.argsort(self.who + self.rng.random(len(self.who)))
        self.film, self.level = self.film[order], self.level[order]

    def draw(self, n_people: int):
        who = self.rng.choice(len(self.size), n_people)
        size = self.size[who]
        shown = np.minimum(self.rng.integers(self.FEWEST, self.MAX_SHOWN + 1, n_people), size // 2)
        offset = self.rng.integers(0, size)[:, None] + np.arange(self.MAX_SHOWN + self.TARGETS)
        place = np.arange(self.MAX_SHOWN + self.TARGETS)
        at = self.start[who][:, None] + offset % size[:, None]
        film, level = self.film[at].astype(np.int64), self.level[at].astype(np.int64)
        # A target slot follows the shown ones directly and must not wrap round to them.
        first = film[:, :self.MAX_SHOWN], np.where(place[:self.MAX_SHOWN] < shown[:, None], level[:, :self.MAX_SHOWN], 0)
        use = (place >= self.MAX_SHOWN) & (place < size[:, None])
        # People with few ratings: everything after the shown answers is a target.
        use |= (place >= shown[:, None]) & (size[:, None] <= self.MAX_SHOWN + 10) & (place < size[:, None])
        target = np.where(use, level >= 2 * ev.LIKED, False).astype(np.float32)
        return [torch.tensor(a, device=self.device) for a in (*first, film, target, use)]


class PageBatches(Batches):
    """The same replay, but the network only hears what the page would: loved films and at most two dislikes."""

    LOVED, NOT_FOR_ME = 9, 3    # 4.5 and 1.5 stars
    FEWEST = 8                  # of 8 to 20 ratings, about half are loved

    def draw(self, n_people: int):
        film, level, target, liked, use = super().draw(n_people)
        loved, nope = level >= 2 * ev.LIKED, (level > 0) & (level <= 5)
        allowed = torch.tensor(self.rng.integers(0, 3, n_people), device=self.device)[:, None]
        nope &= nope.cumsum(1) <= allowed
        heard = torch.where(loved, self.LOVED, torch.where(nope, self.NOT_FOR_ME, 0))
        # Somebody who loved nothing among the shown films would never get past the first screen.
        return film, heard, target, liked, use & loved.any(1, keepdim=True)
