import type { Header } from './data';

const CONTENDERS = 30,
  ROUNDS = 200,
  // Lower lets one film win a filter again; higher costs horror fans 12 points of accuracy (docs/METHOD.md).
  MAX_PRICE = 0.6,
  PARTNERS = 3;

/**
 * Every filter has its own crowd favourite. Its price is learned on the spot from people kept out of training,
 * like src/crowd.py but with a tighter share for the three places, so that one film does not become everybody's answer.
 */
export class Crowd {
  private readonly rows: Uint16Array;
  private readonly scores: Uint8Array;

  constructor(
    file: ArrayBuffer,
    private readonly size: Header['crowd'],
  ) {
    this.rows = new Uint16Array(file, 0, size.films);
    this.scores = new Uint8Array(file, size.films * 2, size.films * size.people);
  }

  prices(possible: (row: number) => boolean, cost: (row: number) => number, people: number, cap: number): Map<number, number> {
    const { films, floor } = this.size,
      result = new Map<number, number>();
    const inside = Array.from({ length: films }, (_, i) => i).filter(i => possible(this.rows[i]!));
    if (inside.length < 2) return result;
    const cases = this.cases(people);
    const score = (one: readonly number[], film: number): number =>
      one.reduce((sum, p) => sum + (this.scores[p * films + film]! / 255) * floor - floor, 0) - cost(this.rows[film]!);

    // Only films near the top for somebody can ever win.
    const near = new Set<number>();
    const table = cases.map(one => {
      const all = inside.map(film => score(one, film));
      const bar = [...all].sort((a, b) => b - a)[Math.min(CONTENDERS, all.length) - 1]!;
      all.forEach((v, i) => {
        if (v >= bar) near.add(i);
      });
      return all;
    });
    const columns = [...near],
      flat = new Float32Array(cases.length * columns.length);
    table.forEach((all, c) =>
      columns.forEach((i, j) => {
        flat[c * columns.length + j] = all[i]!;
      }),
    );

    const price = learn(flat, cases.length, columns.length, Math.max(cap, 3 / inside.length));
    columns.forEach((i, j) => {
      if (price[j]! > 0) result.set(this.rows[inside[i]!]!, Math.min(price[j]!, MAX_PRICE));
    });
    return result;
  }

  private cases(people: number): number[][] {
    const n = this.size.people,
      everyone = Array.from({ length: n }, (_, i) => i);
    if (people === 1) return everyone.map(i => [i]);
    return Array.from({ length: PARTNERS }, (_, k) => everyone.map(i => [i, (i + 1 + k * 97) % n])).flat();
  }
}

/** Raise a film's price while it wins more than its share, lower it while it wins less. */
function learn(score: Float32Array, cases: number, films: number, cap: number): Float32Array {
  const price = new Float32Array(films),
    wins = new Float32Array(films);
  for (let round = 0; round < ROUNDS; round++) {
    wins.fill(0);
    for (let c = 0; c < cases; c++) {
      let best = 0,
        top = -Infinity;
      for (let j = 0; j < films; j++) {
        const v = score[c * films + j]! - price[j]!;
        if (v > top) {
          top = v;
          best = j;
        }
      }
      wins[best]! += 1 / cases;
    }
    const step = 2 * (1 - round / ROUNDS) + 0.05;
    for (let j = 0; j < films; j++) price[j] = Math.max(0, price[j]! + step * Math.max(wins[j]! - 0.9 * cap, -cap));
  }
  return price;
}
