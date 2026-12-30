import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { readFilms } from './data';
import { emptyFlow, flowReducer, type Action } from './flow';
import { hasGenre } from './genres';
import { questions, verdict } from './guess';
import { inviteLink, readInvite } from './invite';
import { newPerson, onlyKnown } from './people';
import { bringCloser, dealWall, outsiders, search } from './wall';
import { atLeast } from './evidence';
import { shareInWords } from './words';
import type { Person } from '../types/flow';

const films = readFilms(JSON.parse(readFileSync('public/data/films.json', 'utf8'))),
  byId = new Map(films.map(f => [f.id, f]));
const run = (...actions: Action[]) => actions.reduce(flowReducer, emptyFlow(null));

describe('the wall', () => {
  const wall = dealWall(films, [], 'Sci-Fi');
  it('holds nine films of its genre, one per series', () => {
    expect(wall).toHaveLength(9);
    expect(wall.every(f => hasGenre(f, 'Sci-Fi'))).toBe(true);
    expect(new Set(wall.map(f => f.series)).size).toBe(9);
  });
  it('never repeats a film when new ones are hung', () => {
    const ids = wall.map(f => f.id);
    expect(dealWall(films, ids, 'Sci-Fi').some(f => ids.includes(f.id))).toBe(false);
  });
  it('keeps loved films and at least three unrelated ones when closer films arrive', () => {
    const ids = wall.map(f => f.id),
      loved = ids.slice(0, 2),
      near = films.filter(f => hasGenre(f, 'Sci-Fi')).map(f => f.id);
    let state = ids,
      shown = ids,
      arrived: number[] = [];
    for (let i = 0; i < 8; i++) {
      const next = bringCloser(films, state, loved, shown, new Set(arrived), near, 'Sci-Fi');
      state = next.wall;
      shown = [...shown, ...next.arrivals];
      arrived = [...arrived, ...next.arrivals];
    }
    expect(state).toEqual(expect.arrayContaining(loved));
    expect(state.filter(id => ids.includes(id) && !loved.includes(id)).length).toBeGreaterThanOrEqual(3);
    expect(new Set(state).size).toBe(9);
  });
  it('offers disliked films only from genres that were not chosen', () => {
    const six = outsiders(films, [], ['Comedy', 'Drama']);
    expect(six).toHaveLength(6);
    expect(six.some(f => hasGenre(f, 'Comedy') || hasGenre(f, 'Drama'))).toBe(false);
  });
  it('is searched with or without Turkish letters', () => {
    expect(search(films, 'dovus kulubu')[0]?.title).toBe('Fight Club');
    expect(search(films, 'BAŞLANGIÇ')[0]?.title).toBe('Inception');
    expect(search(films, 'x')).toEqual([]);
  });
});

describe('the flow', () => {
  it('keeps at most three genres and two disliked films', () => {
    const flow = run(
      { type: 'open', people: 1 },
      ...(['Comedy', 'Drama', 'War', 'Crime'] as const).map(genre => ({ type: 'genre' as const, who: 0, genre })),
      ...[1, 2, 3].map(id => ({ type: 'nope' as const, who: 0, id })),
    );
    expect(flow.people[0]!.genres).toEqual(['Comedy', 'Drama', 'War']);
    expect(flow.people[0]!.nope).toEqual([1, 2]);
  });
  it('never holds one film as both loved and disliked', () => {
    const flow = run({ type: 'open', people: 1 }, { type: 'love', who: 0, id: 7 }, { type: 'nope', who: 0, id: 7 });
    expect(flow.people[0]).toMatchObject({ loved: [], nope: [7] });
  });
  it('goes back without losing answers', () => {
    const flow = run({ type: 'open', people: 2 }, { type: 'name', who: 1, name: 'Ege' }, { type: 'back' }, { type: 'open', people: 2 });
    expect(flow.people[1]!.name).toBe('Ege');
  });
});

describe('the guessing round', () => {
  const ids = films.slice(0, 24).map(f => f.id);
  const person = (from: number): Person => ({ ...newPerson(''), shown: ids.slice(from, from + 12), loved: ids.slice(from, from + 5) });
  it('asks about films only one of them lit, with exactly one right answer', () => {
    const people: [Person, Person] = [person(0), person(12)],
      list = questions(people, byId, [0, 1]);
    expect(list).toHaveLength(4);
    for (const q of list) expect(q.options.filter(id => people[q.about]!.loved.includes(id))).toEqual([q.right]);
  });
  it('lets an invited person answer alone', () => expect(questions([person(0), person(12)], byId, [1]).every(q => q.guesser === 1)).toBe(true));
  it('stays silent when there is nothing to ask', () => expect(questions([newPerson(''), newPerson('')], byId, [0, 1])).toEqual([]));
  it('has a verdict for every score', () => {
    for (let r = 0; r <= 4; r++) expect(verdict(r, 4)).toBeTruthy();
  });
});

describe('an invitation', () => {
  it('survives the trip, Turkish letters included', () => {
    vi.stubGlobal('location', { origin: 'https://x.test', pathname: '/' });
    const sent = { ...newPerson('Çağrı Işık'), loved: [1, 2], nope: [3], shown: [1, 2, 3] };
    expect(readInvite(new URL(inviteLink(sent)).hash)).toEqual(sent);
  });
  it('is ignored when it is broken', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    expect(readInvite('#davet=!!')).toBeNull();
    expect(readInvite('#davet=e30')).toBeNull();
    expect(readInvite('')).toBeNull();
  });
});

it('films that the list does not know are left out everywhere', () => {
  const person: Person = { ...newPerson(''), loved: [318, -5], nope: [-6], shown: [318, -7] };
  expect(onlyKnown([person], byId)[0]).toMatchObject({ loved: [318], nope: [], shown: [318] });
});

describe('small sums', () => {
  it('knows the odds of luck', () => {
    expect(atLeast(1, 2, 0.5)).toBeCloseTo(0.75);
    expect(atLeast(0, 5, 0.2)).toBe(1);
  });
  it('says shares in words', () => expect([0.7, 0.5, 0.34, 0.1, 0.03].map(shareInWords)).toEqual(['yarısından fazlası', 'yarısı', 'üçte biri', 'onda biri', 'yalnızca %3 kadarı']));
});
