import type { Pick } from '../engine/protocol';
import type { Person } from '../types/flow';
import type { Film } from './data';
import { GENRE_NAMES, genresOf } from './genres';
import { nameOf } from './people';
import { listed } from './words';

export const LEVEL_TEXT: Record<number, string> = { 0: 'Herkesin bildiği', 1: 'Daha az bilinen', 2: 'Keşif' };

const lasting = (minutes: number): string => [Math.floor(minutes / 60) && `${Math.floor(minutes / 60)} sa`, minutes % 60 && `${minutes % 60} dk`].filter(Boolean).join(' ');

export const factsOf = (film: Film): string => [film.turkish !== film.title && film.turkish, String(film.year), film.minutes && lasting(film.minutes)].filter(Boolean).join(', ');

export const genreText = (film: Film): string =>
  listed(
    genresOf(film)
      .slice(0, 3)
      .map((g, i) => (i ? GENRE_NAMES[g].toLocaleLowerCase('tr') : GENRE_NAMES[g])),
  );

export function chanceText(pick: Pick, people: Person[], me: number): string {
  const percent = (c: number): string => `%${Math.round(c * 100)}`;
  if (pick.chances.length === 1) return `Sevme ihtimalin ${percent(pick.chances[0]!)}`;
  return `Sevme ihtimali: ${pick.chances.map((c, who) => `${nameOf(people[who], who, me)} ${percent(c)}`).join(', ')}`;
}

export const trailerLink = (film: Film): string => `https://www.youtube.com/results?search_query=${encodeURIComponent(`${film.title} ${film.year} fragman`)}`;

export const wikipediaLink = (film: Film): string | undefined =>
  film.wikipedia && (film.wikipedia.startsWith('http') ? film.wikipedia : `https://en.wikipedia.org/wiki/${encodeURIComponent(film.wikipedia.replaceAll(' ', '_'))}`);
