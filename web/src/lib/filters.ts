import type { Film } from './data';
import { hasGenre, type Genre } from './genres';

export const MOODS = ['funny', 'warm', 'romantic', 'exciting', 'tense', 'scary', 'thoughtful'] as const;
export const SENSITIVE = ['gore', 'sex', 'sexual_violence', 'suicide', 'child_animal_harm'] as const;
export type Mood = (typeof MOODS)[number];
export type Sensitive = (typeof SENSITIVE)[number];

// Bit order written by src/export_site.py.
const BITS = [...MOODS, 'tearful_yes', 'tearful_no', 'happy', 'sad', 'easy', 'focus', 'slow', ...SENSITIVE] as const;
const has = (film: Film, label: (typeof BITS)[number]): boolean => ((film.labels >> BITS.indexOf(label)) & 1) === 1;
// Only 59% of slow films are labelled slow, so the wish lowers them a little instead of removing them.
const SLOW_COST = -Math.log(0.85);
export const EXPLORE_LIMIT = 10_000;

export interface Wishes {
  moods: Mood[];
  noTears: boolean;
  happy: boolean;
  easy: boolean;
  notSlow: boolean;
  avoid: Sensitive[];
  genres: Genre[];
  notGenres: Genre[];
  stars: number;
  minutes: number;
  language: '' | 'english' | 'other';
  since: number;
  explore: boolean;
}
export type WishKey = 'moods' | 'noTears' | 'happy' | 'easy' | `avoid:${Sensitive}` | 'genres' | 'notGenres' | 'stars' | 'minutes' | 'language' | 'since' | 'explore';

export const NO_WISHES: Wishes = {
  moods: [],
  noTears: false,
  happy: false,
  easy: false,
  notSlow: false,
  avoid: [],
  genres: [],
  notGenres: [],
  stars: 0,
  minutes: 0,
  language: '',
  since: 1970,
  explore: false,
};

/** One test per wish, so the page can tell which wish removes the most. A film whose answer is unknown never passes. */
export function tests(w: Wishes): [WishKey, (film: Film) => boolean][] {
  const list: [WishKey, (film: Film) => boolean][] = [];
  if (w.moods.length) list.push(['moods', f => w.moods.some(m => has(f, m))]);
  if (w.noTears) list.push(['noTears', f => has(f, 'tearful_no') && !has(f, 'tearful_yes')]);
  if (w.happy) list.push(['happy', f => has(f, 'happy') && !has(f, 'sad')]);
  if (w.easy) list.push(['easy', f => has(f, 'easy') && !has(f, 'focus')]);
  for (const kind of w.avoid) list.push([`avoid:${kind}`, f => f.checked && !has(f, kind)]);
  if (w.genres.length) list.push(['genres', f => w.genres.some(g => hasGenre(f, g))]);
  if (w.notGenres.length) list.push(['notGenres', f => !w.notGenres.some(g => hasGenre(f, g))]);
  if (w.stars) list.push(['stars', f => f.stars >= w.stars]);
  if (w.language) list.push(['language', f => f.language === (w.language === 'english' ? 1 : 2)]);
  if (w.minutes) list.push(['minutes', f => f.minutes !== undefined && f.minutes <= w.minutes]);
  if (w.explore) list.push(['explore', f => f.rated < EXPLORE_LIMIT]);
  list.push(['since', f => f.year >= w.since]);
  return list;
}

export const cost = (w: Wishes, film: Film): number => (w.notSlow && has(film, 'slow') ? SLOW_COST : 0);
export const isTearful = (film: Film): boolean => has(film, 'tearful_yes');
export const moodsOf = (film: Film): Mood[] => MOODS.filter(m => has(film, m));

/** The year has ready-made prices; anything else needs a price of its own. */
export const needsOwnPrice = (w: Wishes): boolean => tests(w).some(([key]) => key !== 'since') || w.notSlow;

export interface Left {
  left: number;
  without: [WishKey, number][];
}

export function count(films: Film[], blocked: Set<number>, w: Wishes): Left {
  const list = tests(w),
    without = new Map<WishKey, number>();
  let left = 0;
  for (const film of films) {
    if (!film.offered || blocked.has(film.row)) continue;
    const failed = list.filter(([, test]) => !test(film));
    if (!failed.length) left++;
    else if (failed.length === 1) without.set(failed[0]![0], (without.get(failed[0]![0]) ?? 0) + 1);
  }
  return { left, without: [...without].map(([key, n]): [WishKey, number] => [key, n + left]).sort((a, b) => b[1] - a[1]) };
}
