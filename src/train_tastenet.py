"""Train one TasteNet and judge it on the people EASE never saw. Usage: train_tastenet.py name layers width dropout steps [seed]"""

import sys
import time

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from torch.nn.functional import binary_cross_entropy_with_logits as bce

import baselines as bl
import ease
import evaluate as ev
import tastenet as tn

OUT = ev.P / "models"
PRACTICE = OUT / "practice.pkl"


def practice(train, films) -> dict:
    """Held-out training people: ten answers, up to twenty films to predict, and what the older models say about those."""
    if PRACTICE.exists():
        return pd.read_pickle(PRACTICE)
    from run_ease import EaseTaste
    some = train[train.user_id.isin(ease.holdout_users(train))].copy()
    some["key"] = np.random.default_rng(1).random(len(some))
    some = some.sort_values(["user_id", "key"])
    position, n = some.groupby("user_id").cumcount(), ev.MAIN_ANSWERS
    shown, target = some[position < n], some[(position >= n) & (position < n + 20)]
    liked = (target.rating >= ev.LIKED).to_numpy()
    taste = EaseTaste(train, films, n)
    taste.films = bl.load_films(train, films.tags_before, without=ease.holdout_users(train))
    old = taste.features(shown, target.user_id, target.movie_id)
    result = {"shown": shown, "target": target, "liked": liked, "old": old[["quality", "leniency", "tags", "ease"]]}
    pd.to_pickle(result, PRACTICE)
    return result


def judge(p: dict, net_score: np.ndarray | None) -> dict[str, tuple[float, float]]:
    """Fit on half of the people, report log loss and 'best film liked' on the other half."""
    who = pd.factorize(p["target"].user_id)[0]
    fit, old, result = who % 2 == 0, p["old"].to_numpy(), {}
    tables = {"old": old} if net_score is None else {"net": net_score[:, None], "old+net": np.column_stack([old, net_score])}
    for name, table in tables.items():
        chance = LogisticRegression(alpha=0.01, max_iter=500).fit(table[fit], p["liked"][fit]).predict_proba(table[~fit])[:, 1]
        best = pd.DataFrame({"who": who[~fit], "p": chance, "liked": p["liked"][~fit]}).sort_values("p").groupby("who").liked.last().mean()
        result[name] = log_loss(p["liked"][~fit], chance), best
    return result


def fit(train: pd.DataFrame, films, layers: int, width: int, dropout: float, total: int, seed: int = 0, watch=None, kind=tn.Batches) -> tn.TasteNet:
    """Learn from the given people only; watch(net, step, loss) is called six times."""
    torch.manual_seed(seed)
    batches = kind(train, films, "mps", seed)
    net = tn.TasteNet(len(films.index), width, layers, dropout=dropout).to("mps")
    tables = [w for n, w in net.named_parameters() if n.startswith(("film_", "level"))]
    rest = [w for n, w in net.named_parameters() if not n.startswith(("film_", "level"))]
    best_rate, warm = 2e-3, 300
    optimiser = torch.optim.AdamW([{"params": tables, "weight_decay": 0.0}, {"params": rest, "weight_decay": 0.01}], lr=best_rate)
    # The budget counts steps, not minutes: a slower network must not get less practice than a faster one.
    for step in range(total):
        rate = best_rate * min(1, (step + 1) / warm) * (0.02 + 0.98 * 0.5 * (1 + np.cos(np.pi * step / total)))
        for group in optimiser.param_groups:
            group["lr"] = rate
        net.train()
        shown, level, target, liked, use = batches.draw(1024)
        loss = (bce(net(shown, level, target), liked, reduction="none") * use).sum() / use.sum()
        optimiser.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optimiser.step()
        if (step + 1) % 1000 == 0:
            batches.shuffle()
        if watch and (step + 1) % (total // 6) == 0:
            watch(net, step + 1, loss.item())
    return net.to("cpu")


def main() -> None:
    name, layers, width, dropout, total = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
    train = pd.read_parquet(ev.SPLIT / "train.parquet", columns=["user_id", "movie_id", "rating"])
    films = bl.load_films(train)
    p = practice(train, films)
    train, begin = train[~train.user_id.isin(ease.holdout_users(train))], time.time()

    def watch(net, step, loss):
        now = judge(p, tn.score(net, p["shown"], films, p["target"].user_id, p["target"].movie_id, "mps"))
        print(f"{name} {(time.time() - begin) / 60:4.1f} min, step {step:6}, train {loss:.4f}  net {now['net'][0]:.4f}  old+net {now['old+net'][0]:.4f}", flush=True)

    net = fit(train, films, layers, width, dropout, total, int(sys.argv[6]) if len(sys.argv) > 6 else 0, watch)
    tn.save(net, OUT / f"tastenet_{name}.pt")
    now = judge(p, tn.score(tn.load(OUT / f"tastenet_{name}.pt"), p["shown"], films, p["target"].user_id, p["target"].movie_id))
    print(f"FINAL {name} steps {total}: " + "  ".join(f"{k} log loss {a:.4f} best liked {b:.1%}" for k, (a, b) in (judge(p, None) | now).items()), flush=True)


if __name__ == "__main__":
    main()
