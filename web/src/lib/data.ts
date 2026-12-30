import { z } from 'zod';

/** Short keys keep the file small; Film below is what the rest of the code uses. */
const card = z.object({
  id: z.number(),
  t: z.string(),
  tr: z.string().optional(),
  y: z.number(),
  m: z.number().optional(),
  d: z.string().optional(),
  w: z.string().optional(),
  g: z.number(),
  r: z.number(),
  s: z.number(),
  l: z.number(),
  k: z.number(),
  n: z.number(),
  o: z.number(),
  x: z.array(z.number()),
  q: z.number().default(0),
  f: z.number(),
  z: z.number().default(0),
});

const header = z.object({
  layout: z.record(z.string(), z.object({ at: z.number(), shape: z.array(z.number()), type: z.enum(['int8', 'uint16', 'uint32', 'float32']) })),
  films: z.number(),
  coefficients: z.object({ tags: z.number(), net: z.number(), start: z.number() }),
  crowd: z.object({ people: z.number(), films: z.number(), floor: z.number() }),
  levels: z.array(z.number()).length(3),
  minLevel: z.number(),
  levelMargin: z.number(),
  prices: z.array(z.object({ people: z.number(), since: z.number(), level: z.number(), films: z.array(z.number()), price: z.array(z.number()) })),
  usualTraits: z.array(z.number()),
  usualGenres: z.array(z.number()),
  closeness: z.array(z.number()).length(2),
});

export type Header = z.infer<typeof header>;

export interface Film {
  id: number;
  row: number;
  title: string;
  turkish?: string;
  year: number;
  minutes?: number;
  director?: string;
  wikipedia?: string;
  genres: number;
  rated: number;
  stars: number;
  labels: number;
  checked: boolean;
  language: number;
  offered: boolean;
  traits: number[];
  /** 0 for a film that stands alone or opens its series; `series` is the id of that first film. */
  place: number;
  series: number;
  slow: boolean;
}

export interface SiteData {
  films: Film[];
  rowOf: Map<number, number>;
  header: Header;
  model: ArrayBuffer;
}

export function readFilms(raw: unknown): Film[] {
  return z
    .array(card)
    .parse(raw)
    .map((c, row) => ({
      id: c.id,
      row,
      title: c.t,
      turkish: c.tr,
      year: c.y,
      minutes: c.m,
      director: c.d,
      wikipedia: c.w,
      genres: c.g,
      rated: c.r,
      stars: c.s,
      labels: c.l,
      checked: c.k === 1,
      language: c.n,
      offered: c.o === 1,
      traits: c.x,
      place: c.q,
      series: c.f,
      slow: c.z === 1,
    }));
}

export function assemble(films: Film[], rawHeader: unknown, model: ArrayBuffer): SiteData {
  const parsed = header.parse(rawHeader);
  if (parsed.films !== films.length) throw new Error('Film listesi ile model aynı sürümden değil');
  return { films, rowOf: new Map(films.map(f => [f.id, f.row])), header: parsed, model };
}

/** The worker is named after the page's address, so the data is found in whatever folder the site lives. */
export async function fetchFile(name: string): Promise<Response> {
  const reply = await fetch(new URL(`data/${name}`, self.name));
  if (!reply.ok) throw new Error(`${name} indirilemedi (${reply.status})`);
  return reply;
}
