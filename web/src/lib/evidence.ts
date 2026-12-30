import type { Film, SiteData } from './data';
import { GENRES, type Genre } from './genres';
import traitList from './traits.json';

interface Trait {
  key: string;
  films: string;
  says: string | null;
  plain: boolean;
}
export const TRAITS: Trait[] = traitList;
const MIN_FILMS = 3,
  MIN_LIFT = 1.6,
  LUCK_ALONE = 0.01,
  LUCK = 0.1,
  LUCK_TOGETHER = 0.002;

/** The odds of at least `k` successes in `n` tries by luck alone. */
export function atLeast(k: number, n: number, p: number): number {
  let term = (1 - p) ** n,
    below = 0;
  for (let i = 0; i < k; i++) {
    below += term;
    term *= (((n - i) / (i + 1)) * p) / (1 - p);
  }
  return Math.max(0, 1 - below);
}

export const has = (film: Film, i: number): boolean => film.traits.includes(i);

interface Sign {
  count: number;
  lift: number;
  luck: number;
}

/** What the answers show more often than luck would, as in src/insight.py. */
export class Evidence {
  constructor(
    private readonly data: SiteData,
    private readonly typical: Float32Array,
  ) {}

  private signs(loved: Film[]): Sign[] {
    return TRAITS.map((_, i) => {
      const count = loved.filter(f => has(f, i)).length,
        usual = this.data.header.usualTraits[i]!;
      return { count, lift: count / Math.max(loved.length * usual, 1e-9), luck: atLeast(count, loved.length, usual) };
    });
  }

  private ordered(luck: number[], good: (i: number) => boolean): number[] {
    return luck
      .map((_, i) => i)
      .filter(good)
      .sort((a, b) => Number(TRAITS[a]!.plain) - Number(TRAITS[b]!.plain) || luck[a]! - luck[b]!);
  }

  own(loved: Film[]): number[] {
    const e = this.signs(loved);
    return this.ordered(
      e.map(x => x.luck),
      i => e[i]!.count >= MIN_FILMS && e[i]!.lift >= MIN_LIFT && e[i]!.luck <= LUCK_ALONE,
    );
  }

  shared(a: Film[], b: Film[]): number[] {
    const x = this.signs(a),
      y = this.signs(b),
      both = x.map((e, i) => e.luck * y[i]!.luck);
    return this.ordered(
      both,
      i => Math.min(x[i]!.count, y[i]!.count) >= MIN_FILMS && Math.min(x[i]!.lift, y[i]!.lift) >= MIN_LIFT && Math.max(x[i]!.luck, y[i]!.luck) <= LUCK && both[i]! <= LUCK_TOGETHER,
    );
  }

  link(i: number, film: Film): string | undefined {
    return has(film, i) ? (TRAITS[i]!.says ?? undefined) : undefined;
  }

  /** Among the clear traits, prefer one that the recommended film can answer. */
  best(found: number[], film: Film): number {
    const clear = found.filter(i => !TRAITS[i]!.plain),
      names = clear.length ? clear : found;
    return names.slice(0, 3).find(i => this.link(i, film)) ?? names[0]!;
  }

  mainGenre(loved: Film[]): Genre | null {
    const luck = GENRES.map((_, i) => atLeast(loved.filter(f => (f.genres >> i) & 1).length, loved.length, this.data.header.usualGenres[i]!));
    const i = luck.indexOf(Math.min(...luck));
    return luck[i]! < 0.03 && loved.filter(f => (f.genres >> i) & 1).length >= 3 ? GENRES[i]! : null;
  }

  closeness(a: Float32Array, b: Float32Array): number {
    // Only films on offer: a film nobody rated gets the same extreme number from everyone and would make all couples look alike.
    const rows = this.data.films.filter(f => f.offered).map(f => f.row);
    const x = rows.map(r => a[r]! - this.typical[r]!),
      y = rows.map(r => b[r]! - this.typical[r]!);
    const mx = x.reduce((s, v) => s + v, 0) / rows.length,
      my = y.reduce((s, v) => s + v, 0) / rows.length;
    let xy = 0,
      xx = 0,
      yy = 0;
    x.forEach((v, i) => {
      const p = v - mx,
        q = y[i]! - my;
      xy += p * q;
      xx += p * p;
      yy += q * q;
    });
    return xy / Math.sqrt(xx * yy);
  }
}
