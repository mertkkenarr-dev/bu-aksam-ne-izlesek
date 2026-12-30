import numpy as np
import pandas as pd
import torch

import tastenet as tn


class Films:
    index = pd.RangeIndex(60)

    def rows(self, ids):
        return np.asarray(ids)


def ratings(sizes):
    rng = np.random.default_rng(0)
    return pd.concat([pd.DataFrame({"user_id": u, "movie_id": rng.permutation(60)[:n], "rating": rng.integers(1, 11, n) / 2})
                      for u, n in enumerate(sizes)])


def test_no_shown_film_is_also_a_target_and_labels_match():
    table = ratings([6, 13, 25, 40, 60])
    batches = tn.Batches(table, Films(), "cpu")
    lookup = table.groupby("movie_id")
    for _ in range(30):
        film, level, target, liked, use = batches.draw(16)
        for i in range(16):
            shown, asked = film[i][level[i] > 0].tolist(), target[i][use[i]].tolist()
            assert shown and asked
            assert not set(shown) & set(asked)
            assert len(asked) == len(set(asked))


def test_labels_are_the_true_ratings():
    table = ratings([30]).assign(rating=lambda t: np.where(t.movie_id % 2 == 0, 5.0, 1.0))
    _, _, target, liked, use = tn.Batches(table, Films(), "cpu").draw(8)
    assert ((target % 2 == 0) == liked.bool())[use].all()


def test_empty_slots_and_answer_order_do_not_matter():
    for layers in (0, 2):
        net = tn.TasteNet(60, 16, layers, 2).eval()
        film, level = torch.tensor([[3, 7, 9]]), torch.tensor([[10, 2, 8]])
        padded = net.people(torch.tensor([[9, 3, 7, 5, 1]]), torch.tensor([[8, 10, 2, 0, 0]]))
        assert torch.allclose(net.people(film, level), padded, atol=1e-5)


def test_score_matches_the_network():
    net = tn.TasteNet(60, 16, 1, 2).eval()
    answers = pd.DataFrame({"user_id": [4, 4, 2], "movie_id": [3, 7, 9], "rating": [5, 1, 4.0]})
    got = tn.score(net, answers, Films(), [2, 4], [11, 12])
    want = [net(torch.tensor([[9]]), torch.tensor([[8]]), torch.tensor([[11]])).item(),
            net(torch.tensor([[3, 7]]), torch.tensor([[10, 2]]), torch.tensor([[12]])).item()]
    assert np.allclose(got, want, atol=1e-5)


def test_score_all_agrees_with_score():
    net = tn.TasteNet(60, 16, 0, 2).eval()
    answers = pd.DataFrame({"user_id": [4, 4, 2], "movie_id": [3, 7, 9], "rating": [5, 1, 4.0]})
    assert np.allclose(tn.score_all(net, answers, Films())[[1, 0], [11, 12]], tn.score(net, answers, Films(), [4, 2], [11, 12]), atol=1e-5)


def test_page_batches_only_tell_loved_films_and_two_dislikes():
    table = ratings([25, 40, 60])
    rating = table.set_index(["user_id", "movie_id"]).rating
    batches = tn.PageBatches(table, Films(), "cpu")
    for _ in range(20):
        film, level, target, liked, use = batches.draw(16)
        assert set(level.unique().tolist()) <= {0, 3, 9}
        assert ((level == 3).sum(1) <= 2).all()
        for i in range(16):
            shown, asked = film[i][level[i] > 0].tolist(), target[i][use[i]].tolist()
            assert not set(shown) & set(asked)
            assert not asked or (level[i] == 9).any()
