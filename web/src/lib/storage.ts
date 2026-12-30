import { z } from 'zod';
import { newPerson } from './people';
import type { Person } from '../types/flow';

const SEEN = 'yazlik-onerilenler',
  LAST = 'yazlik-son-aksam';
const people = z
  .array(z.object({ name: z.string(), loved: z.array(z.number()).min(1), nope: z.array(z.number()) }))
  .min(1)
  .max(2);

function read<T>(key: string, shape: z.ZodType<T>, empty: T): T {
  try {
    const found = localStorage.getItem(key);
    return found === null ? empty : shape.parse(JSON.parse(found));
  } catch (error) {
    console.warn(`${key} okunamadı, boş sayılıyor`, error);
    return empty;
  }
}

function write(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (error) {
    console.warn(`${key} saklanamadı`, error);
  }
}

export const readSeen = (): number[] => read(SEEN, z.array(z.number()), []);
export const writeSeen = (ids: number[]): void => write(SEEN, ids);
export const readLast = (): Person[] => read(LAST, people, []).map(p => ({ ...newPerson(p.name), loved: p.loved, nope: p.nope }));
export const writeLast = (list: Person[]): void =>
  write(
    LAST,
    list.map(({ name, loved, nope }) => ({ name, loved, nope })),
  );
