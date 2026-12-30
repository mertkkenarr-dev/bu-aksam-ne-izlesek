import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { Crowd } from './crowd';
import { assemble, readFilms } from './data';
import { NO_WISHES, needsOwnPrice, type Wishes } from './filters';
import { Teller } from './insight';
import { chance, type Answer, type Answers } from './model';
import { Recommender } from './recommend';
import python from './__fixtures__/python.json';

const file = (name: string): ArrayBuffer => {
  const b = readFileSync(`public/data/${name}`);
  return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
};
const json = (name: string): unknown => JSON.parse(readFileSync(`public/data/${name}`, 'utf8'));

const data = assemble(readFilms(json('films.json')), json('model.json'), file('model.bin'));
const crowd = new Crowd(file('crowd.bin'), data.header.crowd);
const recommender = new Recommender(data, crowd),
  teller = new Teller(data, recommender.model.typical);
const row = (id: number): number => data.rowOf.get(id)!;
const answersOf = (people: Record<string, string>[]): Answers[] => people.map(p => new Map(Object.entries(p).map(([id, a]) => [row(Number(id)), a as Answer])));
const wishesOf = (w: Record<string, unknown>): Wishes => ({ ...NO_WISHES, ...w, noTears: w.no_tears === true, notGenres: (w.not_genres ?? []) as Wishes['notGenres'] });

let differing = 0;
describe('the site says the same as the Python model that was tested', () => {
  python.cases.forEach((c, i) => {
    const people = answersOf(c.people as Record<string, string>[]);
    it(`case ${i}`, () => {
      const tastes = people.map(p => recommender.model.taste(p));
      c.chance.forEach((expected, k) => expected.forEach((value, j) => expect(chance(tastes[k]!, row(c.films[j]!))).toBeCloseTo(value, 1.8)));
      const picks = recommender.pick(tastes, recommender.blocked(people, []), NO_WISHES).map(p => p.row);
      expect(picks).toHaveLength(3);
      // One near tie also changes the places after it, so people are counted, not films.
      differing += Number(picks.some((row, k) => data.films[row]!.id !== c.picks[k]));
      const left = recommender.count(people, [], wishesOf(c.wishes));
      expect(left.left).toBe(c.count.left);
      const loved = people.map(p => [...p].filter(([, a]) => a === 'loved').map(([r]) => data.films[r]!));
      const told = teller.tell(
        loved,
        tastes.map(t => t.honest),
        data.films[picks[0]!]!,
      );
      if (!['plain', 'genre', 'far'].includes(c.kind)) expect([told.kind, told.traits]).toEqual([c.kind, c.traits]);
      expect(told.warning !== undefined).toBe(c.warned);
    });
  });
});

it('picks the same films; rounding may only settle a near tie differently', () => expect(differing).toBeLessThanOrEqual(1));

describe('three films', () => {
  const wishes: Wishes = { ...NO_WISHES, moods: ['funny'], avoid: ['gore'], minutes: 125 };
  const people = answersOf(python.cases[1]!.people as Record<string, string>[]),
    tastes = people.map(p => recommender.model.taste(p)),
    blocked = recommender.blocked(people, []);
  it('obey the filters and arrive quickly', () => {
    expect(needsOwnPrice(wishes)).toBe(true);
    const start = performance.now(),
      picks = recommender.pick(tastes, blocked, wishes);
    expect(performance.now() - start).toBeLessThan(2000);
    expect(new Set(picks.map(p => p.row)).size).toBe(3);
    for (const p of picks) expect(data.films[p.row]!.minutes).toBeLessThanOrEqual(125);
  });
  it('never trade much trust for variety', () => {
    const together = recommender.model.together(tastes),
      picks = recommender.pick(tastes, blocked, NO_WISHES);
    const best = Math.max(...data.films.filter(f => f.offered && f.year >= NO_WISHES.since && !blocked.has(f.row)).map(f => together[f.row]!));
    for (const p of picks) expect(together[p.row]!).toBeGreaterThan(best - 1);
    expect(picks.map(p => p.level).every(level => level >= 0)).toBe(true);
  });
  it('are all new after "three others", and only one is new after "seen it"', () => {
    const first = recommender.pick(tastes, blocked, NO_WISHES).map(p => p.row),
      gone = new Set([...blocked, ...first]);
    const others = recommender.pick(tastes, gone, NO_WISHES).map(p => p.row),
      one = recommender.pick(tastes, gone, NO_WISHES, [first[0]!, null, first[2]!]).map(p => p.row);
    expect(others.some(row => first.includes(row))).toBe(false);
    expect([one[0], one[2]]).toEqual([first[0], first[2]]);
    expect(first).not.toContain(one[1]);
  });
  it('shrink honestly when almost nothing fits', () => {
    const narrow: Wishes = { ...NO_WISHES, moods: ['funny'], language: 'other', minutes: 100, stars: 4 };
    const left = recommender.count(people, [], narrow).left;
    expect(recommender.pick(tastes, blocked, narrow)).toHaveLength(Math.min(3, left));
  });
});
