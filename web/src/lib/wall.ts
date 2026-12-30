import type { Film } from './data';
import { hasGenre, genresOf, type Genre } from './genres';
import { PER_WALL } from './people';

/** Famous films from different decades, so that a wall does not only speak to one generation. */
const PERIODS: [number, number][] = [
  [2010, 9999],
  [2000, 2009],
  [1990, 1999],
  [2010, 9999],
  [2000, 2009],
  [1970, 1989],
  [2010, 9999],
  [1990, 1999],
  [2000, 2009],
];
const KEEP_UNRELATED = 3,
  SWAP = 2,
  OLDEST = 1970;

const fit = (film: Film, genre: Genre): number => (hasGenre(film, genre) ? film.rated / genresOf(film).length : 0);

/** Films this person has not been shown, without two parts of the same series on the walls. */
function fresh(films: Film[], shown: number[]): Film[] {
  const ids = new Set(shown),
    series = new Set(films.filter(f => ids.has(f.id)).map(f => f.series));
  return films.filter(f => f.year >= OLDEST && !ids.has(f.id) && !series.has(f.series));
}

export function dealWall(films: Film[], shown: number[], genre: Genre, amount = PER_WALL): Film[] {
  const dealt: Film[] = [];
  for (let i = 0; i < amount; i++) {
    const [from, to] = PERIODS[i % PERIODS.length]!,
      pool = fresh(films, [...shown, ...dealt.map(f => f.id)]).filter(f => fit(f, genre) > 0);
    const period = pool.filter(f => f.year >= from && f.year <= to),
      from2 = period.length ? period : pool;
    if (!from2.length) break;
    dealt.push(from2.reduce((best, f) => (fit(f, genre) > fit(best, genre) ? f : best)));
  }
  return dealt;
}

/**
 * After a tap, films close to the tapped one replace films that were passed over. Some unrelated films always stay:
 * a wall of lookalikes would make a taste seem narrower than it is.
 */
export function bringCloser(
  films: Film[],
  wall: number[],
  loved: number[],
  shown: number[],
  arrived: Set<number>,
  near: number[],
  genre: Genre,
): { wall: number[]; arrivals: number[] } {
  const free = new Map(fresh(films, shown).map(f => [f.id, f])),
    arrivals: Film[] = [];
  for (const id of near) {
    const film = free.get(id);
    if (film && hasGenre(film, genre) && !arrivals.some(a => a.series === film.series)) arrivals.push(film);
    if (arrivals.length === SWAP) break;
  }
  const dark = wall.filter(id => !loved.includes(id)),
    unrelated = dark.filter(id => !arrived.has(id));
  const leaving = [...dark.filter(id => arrived.has(id)), ...unrelated.slice(0, Math.max(0, unrelated.length - KEEP_UNRELATED))].slice(0, arrivals.length);
  const next = [...wall];
  leaving.forEach((id, i) => {
    next[next.indexOf(id)] = arrivals[i]!.id;
  });
  return { wall: next, arrivals: arrivals.slice(0, leaving.length).map(f => f.id) };
}

/** Six famous films, each from a genre the person did not choose. */
export function outsiders(films: Film[], shown: number[], chosen: Genre[], amount = 6): Film[] {
  const picks: Film[] = [],
    taken = new Set<Genre>(chosen);
  for (const film of fresh(films, shown)) {
    const genres = genresOf(film);
    if (!genres.length || genres.some(g => taken.has(g)) || picks.some(p => p.series === film.series)) continue;
    picks.push(film);
    taken.add(genres[0]!);
    if (picks.length === amount) break;
  }
  return picks;
}

const plain = (text: string): string => text.toLocaleLowerCase('tr').normalize('NFD').replace(/\p{M}/gu, '').replace(/ı/g, 'i');

export function search(films: Film[], text: string, amount = 6): Film[] {
  const words = plain(text).split(/\s+/).filter(Boolean);
  if (words.join('').length < 2) return [];
  return films
    .filter(f => {
      const name = plain(`${f.title} ${f.turkish ?? ''}`);
      return words.every(w => name.includes(w));
    })
    .slice(0, amount);
}
