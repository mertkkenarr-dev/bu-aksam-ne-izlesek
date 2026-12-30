from fetch_plots import plot_section

PAGE = """Intro praised by critics.
== Plot ==
A thief enters dreams.
=== Second part ===
He goes home.
== Reception ==
It won four awards.
"""


def test_only_the_plot_is_kept():
    plot, headings = plot_section(PAGE)
    assert "thief" in plot and "goes home" in plot
    assert "awards" not in plot and "praised" not in plot
    assert headings == ["Plot", "Reception"]


def test_page_without_plot():
    assert plot_section("Intro\n== Cast ==\nSomeone") == (None, ["Cast"])


def test_markup_is_removed():
    from clean_plots import clean
    raw = "[[File:a.jpg|thumb|A [[cat]] here]]'''Cobb''' ([[Leonardo DiCaprio|DiCaprio]]) dreams.<ref>{{cite web|title=Best film}}</ref> <!-- note -->{{efn|x}}"
    assert clean(raw) == "Cobb (DiCaprio) dreams."
