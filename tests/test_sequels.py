import numpy as np
import pandas as pd

import sequels


def test_a_later_part_waits_for_everybody(tmp_path, monkeypatch):
    path = tmp_path / "s.csv"
    pd.DataFrame({"movie_id": [20, 30], "needs": [10, 20]}).to_csv(path, index=False)
    monkeypatch.setattr(sequels, "LIST", path)
    s = sequels.Sequels(pd.Index([10, 20, 30, 40]))
    none, first, third = np.array([3]), np.array([0]), np.array([2])
    assert s.too_early([none]).tolist() == [False, True, True, False]
    assert s.too_early([first]).tolist() == [False, False, True, False]
    assert s.too_early([third]).tolist() == [False, False, False, False]
    assert s.too_early([third, none]).tolist() == [False, True, True, False]


def test_the_list_has_no_circles_and_goes_forward_in_time():
    table = pd.read_csv(sequels.LIST)
    needs = dict(zip(table.movie_id, table.needs))
    assert len(needs) == len(table)
    for film in needs:
        seen = set()
        while film in needs:
            assert film not in seen
            seen.add(film)
            film = needs[film]
