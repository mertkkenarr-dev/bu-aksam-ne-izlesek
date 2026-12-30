import { Crowd } from '../lib/crowd';
import { assemble, fetchFile, readFilms, type Film } from '../lib/data';
import { needsOwnPrice } from '../lib/filters';
import { Teller } from '../lib/insight';
import { chance, type Answers } from '../lib/model';
import { Recommender } from '../lib/recommend';
import type { Calls, Liking, Reply, Request } from './protocol';

const NEAR = 40,
  MIN_FAME = 6_000;

interface Ready {
  recommender: Recommender;
  teller: Teller;
  films: Film[];
  row: (id: number) => number;
}

let cards: Promise<Film[]> | null = null;
/** The small file: enough to choose films from while the model is still on its way. */
const filmCards = (): Promise<Film[]> =>
  (cards ??= fetchFile('films.json')
    .then(r => r.json())
    .then(readFilms)
    .catch((error: unknown) => {
      cards = null;
      throw error;
    }));

async function open(): Promise<Ready> {
  const [films, header, model] = await Promise.all([filmCards(), fetchFile('model.json').then(r => r.json()), fetchFile('model.bin').then(r => r.arrayBuffer())]);
  const data = assemble(films, header, model),
    recommender = new Recommender(data, null);
  return {
    recommender,
    teller: new Teller(data, recommender.model.typical),
    films: data.films,
    row: id => {
      const row = data.rowOf.get(id);
      if (row === undefined) throw new Error('Listede olmayan bir film seçilmiş');
      return row;
    },
  };
}

let opening: Promise<Ready> | null = null;
let crowd: Promise<Crowd> | null = null;
const ready = (): Promise<Ready> =>
  (opening ??= open().catch((error: unknown) => {
    opening = null;
    throw error;
  }));

/** Only filters need this file, so it is fetched after the model. */
const withCrowd = ({ recommender }: Ready): Promise<Crowd> =>
  (crowd ??= fetchFile('crowd.bin')
    .then(r => r.arrayBuffer())
    .then(b => new Crowd(b, recommender.data.header.crowd))
    .catch((error: unknown) => {
      crowd = null;
      throw error;
    }));

const answers = ({ row }: Ready, people: Liking[]): Answers[] =>
  people.map(p => new Map([...p.loved.map(id => [row(id), 'loved'] as const), ...p.nope.map(id => [row(id), 'disliked'] as const)]));

const handlers: { [K in Exclude<keyof Calls, 'load'>]: (ask: Calls[K]['ask'], r: Ready) => Calls[K]['reply'] | Promise<Calls[K]['reply']> } = {
  near: ({ id }, { recommender, films, row }) => {
    const alike = recommender.model.similar(row(id));
    // People can only light up films they have seen, so fame counts next to closeness.
    return films
      .filter(f => f.rated >= MIN_FAME && f.id !== id)
      .map(f => [f.id, alike[f.row]! * Math.log(f.rated / 1_000 + 1)] as const)
      .sort((a, b) => b[1] - a[1])
      .slice(0, NEAR)
      .map(([film]) => film);
  },
  portrait: ({ loved }, { teller, films, row }) =>
    teller.one(
      loved.map(id => films[row(id)]!),
      null,
    ),
  count: ({ people, seen, wishes }, r) => r.recommender.count(answers(r, people), seen, wishes),
  recommend: async ({ people, seen, wishes, keep }, r) => {
    const list = answers(r, people),
      tastes = list.map(a => r.recommender.model.taste(a));
    if (needsOwnPrice(wishes)) r.recommender.crowd = await withCrowd(r);
    const places = r.recommender.pick(
      tastes,
      r.recommender.blocked(list, seen),
      wishes,
      keep.map(id => (id === null ? null : r.row(id))),
    );
    const loved = people.map(p => p.loved.map(id => r.films[r.row(id)]!)),
      told = places.map(({ row }) =>
        r.teller.tell(
          loved,
          tastes.map(t => t.honest),
          r.films[row]!,
        ),
      ),
      first = told[0];
    return {
      you: first?.you ?? '',
      picks: places.map(({ row, level }, i) => ({
        id: r.films[row]!.id,
        level,
        chances: tastes.map(t => chance(t, row)),
        // A line answers the sentence above the films, so it only fits when it speaks about the same trait.
        line: String(told[i]!.traits) === String(first?.traits) ? told[i]!.film : undefined,
        warning: told[i]!.warning,
      })),
    };
  },
};

self.onmessage = async ({ data }: MessageEvent<Request>) => {
  const send = (reply: Reply): void => self.postMessage(reply);
  try {
    if (data.name === 'load') {
      ready()
        .then(withCrowd)
        .catch((error: unknown) => console.warn('Model sonra yeniden denenecek', error));
      send({ key: data.key, ok: true, reply: await filmCards() });
      return;
    }
    const handle = handlers[data.name] as (ask: Request['ask'], r: Ready) => unknown;
    send({ key: data.key, ok: true, reply: await handle(data.ask, await ready()) });
  } catch (error) {
    send({ key: data.key, ok: false, message: error instanceof Error ? error.message : String(error) });
  }
};
