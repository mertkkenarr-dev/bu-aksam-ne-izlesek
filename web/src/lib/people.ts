import type { Person } from '../types/flow';

export const MIN_LOVED = 5,
  GOAL = 8,
  MAX_GENRES = 3,
  MAX_NOPE = 2,
  PER_WALL = 9;

export const newPerson = (name: string): Person => ({ name, genres: [], loved: [], nope: [], shown: [], arrived: [], walls: {} });
/** Invitations and saved evenings can name films that a later version no longer has. */
export const onlyKnown = (people: Person[], known: { has: (id: number) => boolean }): Person[] =>
  people.map(p => ({ ...p, loved: p.loved.filter(id => known.has(id)), nope: p.nope.filter(id => known.has(id)), shown: p.shown.filter(id => known.has(id)) }));

/** `me` is the person holding this phone: the second one when they came through an invitation. */
export const nameOf = (person: Person | undefined, who: number, me: number): string => person?.name.trim() || (who === me ? 'Sen' : 'Yanındaki');
