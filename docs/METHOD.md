# Method

## Question

Someone names a few films they love. Will they give a film we have not asked about 4 stars or more? For a pair, both chances are multiplied.

## Data and split

MovieLens 32M: 32 million ratings from about 200,000 people, up to October 2023. People are split, not ratings, so nobody is in two groups.

| Group | Share | Use |
|---|---|---|
| Training | 80% | The model learns from them; 20,000 of them are held out for settings and the mixing step |
| Tuning | 10% | Methods are compared on them |
| Final test | 10% | Opened once, after everything was frozen |

The fingerprints of the split files are in `docs/test_lock.json`; the code refuses to load the final test until it is opened on purpose.

## Model

1. **Tags:** how close a film's viewer tags are to those of the films a person loves (TF-IDF, cosine).
2. **Small network:** every film is a list of numbers; the average over the answers describes the person. Trained on answers shaped like those on the site: loved films and at most two that are not for them.
3. **Mix:** logistic regression turns both into a chance. Films with few ratings are ranked with some doubt; the chance shown is the one before that doubt.

EASE (one ridge regression per film) and a small Transformer were also tried. Leaving EASE out cost nothing measurable and saved 1.8 GB. The Transformer was not measurably better with about ten unordered answers.

## Rules on top

- **Sequels:** a second film is not offered to someone who has not shown that they know the first.
- **Three places:** a film everybody knows, a lesser-known one and a discovery. A lesser-known film gets its place only when the model trusts it almost as much as its best film.
- **Repetition:** films that would win for too many people pay a small price, learned on held-out people. In a simulation, 400 pairs saw 190 different films and the most frequent one reached about 9% of them.

## Final test

First film of the site against the most liked film of the same list. Brackets are 95% intervals, resampled by person.

| | Most liked | This site | Difference |
|---|---|---|---|
| Pair, first film liked by both | 65.7% | 69.8% | +4.1 (2.7 to 5.4) |
| Pair, average of three films | 61.3% | 63.9% | +2.5 (1.8 to 3.3) |
| Pair, at least one of three | 88.9% | 91.0% | |
| Pair, first film disliked by somebody | 7.0% | 4.3% | |
| One person, first film | 82.0% | 88.3% | +6.3 (5.7 to 7.0) |
| One person, average of three films | 79.3% | 84.7% | +5.4 (5.0 to 5.8) |

Average chance shown for the three films against what happened: 64.6% and 63.9% for pairs, 85.2% and 84.7% for one person.

## Limits

- Pairs are strangers matched at random, not couples.
- Only films people chose to watch and rate can be judged. The lists are short and hold few little-known films, so chances for those may be too high.
- Filters were not part of the final test. With the horror filter the same films come back often, because few of them are widely liked; forcing more variety there would cost about 12 points of the model's own chance.
- Mood and content labels were written for this project and compared with viewer tags. They can be incomplete.
- No films after 2023.
