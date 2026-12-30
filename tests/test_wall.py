import pandas as pd

from wall import Wall


def wall(rows):
    w = Wall.__new__(Wall)
    w.moods = pd.DataFrame(rows, columns=["gergin", "romantik"], index=[1, 2, 3])
    return w


def test_portrait_names_the_shared_mood_first():
    assert wall([[4, 0], [3, 1], [0, 9]]).portrait([1, 2], words=1) == ["gergin"]


def test_portrait_of_unknown_films_is_empty():
    assert wall([[4, 0], [3, 1], [0, 9]]).portrait([99]) == []
