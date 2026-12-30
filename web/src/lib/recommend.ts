import type { Crowd } from './crowd';
import type { Film, SiteData } from './data';
import { cost, count, needsOwnPrice, tests, type Left, type Wishes } from './filters';
import { Model, type Answers, type Taste } from './model';

const SIMILARITY_PENALTY = 0.3,
  YEARS = [2010, 2000, 1990, 1980, 1970, 0];

const ANY_LEVEL = -1;

export interface Place {
  row: number;
  level: number;
}

/** A second film waits until everybody showed that they know the first; knowing part three is enough for part two. */
export function tooEarly(films: Film[], people: Answers[]): Set<number> {
  const blocked = new Set<number>();
  for (const answers of people) {
    const known = new Map<number, number>();
    for (const row of answers.keys()) {
      const f = films[row]!;
      known.set(f.series, Math.max(known.get(f.series) ?? -1, f.place));
    }
    for (const f of films) if (f.place > 0 && (known.get(f.series) ?? -1) < f.place - 1) blocked.add(f.row);
  }
  return blocked;
}

export class Recommender {
  readonly model: Model;

  constructor(
    readonly data: SiteData,
    public crowd: Crowd | null,
  ) {
    this.model = new Model(data);
  }

  blocked(people: Answers[], seen: number[]): Set<number> {
    const rows = seen.map(id => this.data.rowOf.get(id)).filter(row => row !== undefined);
    return new Set([...tooEarly(this.data.films, people), ...people.flatMap(p => [...p.keys()]), ...rows]);
  }

  count(people: Answers[], seen: number[], wishes: Wishes): Left {
    return count(this.data.films, this.blocked(people, seen), wishes);
  }

  /**
   * Three places: a film everybody knows, a lesser-known one and a discovery, as long as the model trusts them.
   * `keep` holds films that stay, by place, when only one of them is replaced.
   */
  pick(tastes: Taste[], blocked: Set<number>, wishes: Wishes, keep: (number | null)[] = [null, null, null]): Place[] {
    const { films } = this.data,
      list = tests(wishes);
    const possible = films.filter(f => f.offered && list.every(([, test]) => test(f))).map(f => f.row),
      free = new Set(possible.filter(row => !blocked.has(row) && !keep.includes(row)));
    const together = this.model.together(tastes),
      closest = new Float32Array(films.length),
      places: Place[] = [];
    const settle = (row: number): void => {
      places.push({ row, level: this.levelOf(row) });
      free.delete(row);
      this.model.similar(row).forEach((v, i) => {
        closest[i] = Math.max(closest[i]!, v);
      });
    };
    keep.forEach(row => {
      if (row !== null) this.model.similar(row).forEach((v, i) => (closest[i] = Math.max(closest[i]!, v)));
    });
    const everything = new Set(possible),
      any = this.price(everything, ANY_LEVEL, tastes.length, wishes);
    const trust = (row: number): number => together[row]! - cost(wishes, films[row]!);
    const bestOf = (rows: number[], price: Map<number, number>): number => {
      const score = (row: number): number => trust(row) - (price.get(row) ?? 0) - SIMILARITY_PENALTY * closest[row]!;
      return rows.reduce((best, row) => (score(row) > score(best) ? row : best));
    };
    this.levels(possible).forEach((rows, level) => {
      const kept = keep[level] ?? null;
      if (kept !== null) {
        settle(kept);
        return;
      }
      if (!free.size) return;
      const best = bestOf([...free], any),
        inside = rows.filter(row => free.has(row));
      if (!inside.length) {
        settle(best);
        return;
      }
      // A film of this level is only worth its variety when the model trusts it almost as much as its best film.
      const other = bestOf(inside, this.price(new Set(rows), level, tastes.length, wishes));
      settle(trust(other) >= trust(best) - this.data.header.levelMargin ? other : best);
    });
    return places;
  }

  private levelOf(row: number): number {
    return this.data.header.levels.findIndex(low => this.data.films[row]!.rated >= low);
  }

  /** The films each place would rather choose from; empty when a level is too small to be varied. */
  private levels(possible: number[]): number[][] {
    return this.data.header.levels.map((_, level) => {
      const rows = possible.filter(row => this.levelOf(row) === level);
      return rows.length >= this.data.header.minLevel ? rows : [];
    });
  }

  private price(inside: Set<number>, level: number, people: number, wishes: Wishes): Map<number, number> {
    if (needsOwnPrice(wishes) && this.crowd)
      return this.crowd.prices(
        row => inside.has(row),
        row => cost(wishes, this.data.films[row]!),
        people,
        level === ANY_LEVEL ? 0.02 : 0.03,
      );
    const since = YEARS.find(y => y <= wishes.since) ?? 0;
    const ready = this.data.header.prices.find(p => p.people === people && p.since === since && p.level === level);
    return new Map(ready?.films.map((id, i) => [this.data.rowOf.get(id) ?? -1, ready.price[i]!]));
  }
}
