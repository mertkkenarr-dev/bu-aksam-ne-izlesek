# Bu akşam ne izlesek?

[![ci](https://github.com/mertkkenarr-dev/bu-aksam-ne-izlesek/actions/workflows/ci.yml/badge.svg)](https://github.com/mertkkenarr-dev/bu-aksam-ne-izlesek/actions/workflows/ci.yml)

**[Open the site](https://mertkkenarr-dev.github.io/bu-aksam-ne-izlesek/)** (in Turkish)

Picks tonight's film for one person or a couple. You light up a few films you love; the garden lights go out and three films land on the screen. The model runs in the browser, there is no server.

```mermaid
flowchart LR
  R[MovieLens 32M ratings] --> T[Python: train and test]
  G[Viewer tags] --> T
  W[Wikidata facts] --> E
  L[Film labels] --> E
  T --> E[export_site.py]
  E --> D[(model, films, crowd sample)]
  D --> K[Web worker: chances, filters, variety]
  U[Loved and disliked films] --> K
  K --> S[React screens]
```

## Results

Final test, opened once after everything was frozen, on people never used for any choice. All rules of the site are on. Pairs were matched at random; brackets are 95% intervals.

| | Most liked film | This site | Difference |
|---|---|---|---|
| Both people liked the first film | 65.7% | 69.8% | +4.1 (2.7 to 5.4) |
| Both liked at least one of the three | 88.9% | 91.0% | |
| One person liked the first film | 82.0% | 88.3% | +6.3 (5.7 to 7.0) |

The chances shown are close to what happened (pairs: 64.6% shown, 63.9% true). They could only be checked on films people had chosen to rate, so they may be too high for little-known films. Method and limits: [docs/METHOD.md](docs/METHOD.md).

## Why this stack

- **No server:** the model is 3.9 MB, so answers can stay on the phone.
- **Small network instead of a Transformer:** with about ten unordered answers per person, the Transformer was not measurably better.
- **React, TypeScript, Zod, Radix Dialog:** a finite flow in a reducer, checked data at every boundary, plain CSS for motion.

## Run

```bash
cd web && npm ci && npm run dev
```

Tests: `npm test` in `web/`, `uv run pytest` in the root (tests that need the MovieLens files are skipped without them). The TypeScript engine is tested against answers from the Python model.

<details><summary>Rebuilding the model</summary>

Downloads MovieLens 32M, film pages from Wikipedia and film facts from Wikidata, then trains. Each step was run on its own during the project, not yet as one chain from zero. Run from the root:

```bash
for step in download prepare split fetch_plots fetch_types fetch_runtimes fetch_turkish_titles fetch_facts fetch_sequels \
  load_labels train_ease train_page_net build_variety build_crowd_sample build_level_prices build_insight_reference export_site; do
  uv run python src/$step.py || break
done
```

</details>

## Data

Ratings and tags: MovieLens 32M, F. Maxwell Harper and Joseph A. Konstan, *The MovieLens Datasets*, 2015. Its terms allow transformed data to be shared under the same conditions and rule out commercial use, so the derived files in `web/public/data` carry that license (`LICENSE.txt` there). GroupLens does not endorse this project. Film facts: Wikidata (CC0). Mood and content labels were written for this project and compared with viewer tags; they can be incomplete. Films up to 2023.
