import type { SiteData } from './data';

export const RATING = { loved: 4.5, disliked: 1.5 } as const;
export type Answer = keyof typeof RATING;
/** Film row -> answer. */
export type Answers = Map<number, Answer>;

const DOUBT = 40; // the same number as in src/recommend.py
const WIDTH = 128;

const sigmoid = (x: number): number => 1 / (1 + Math.exp(-x));

/** Abramowitz-Stegun 7.1.26 is exact to 1e-7, far below what a recommendation can notice. */
function erf(x: number): number {
  const t = 1 / (1 + 0.3275911 * Math.abs(x));
  const y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return x < 0 ? -y : y;
}
const gelu = (x: number): number => 0.5 * x * (1 + erf(x / Math.SQRT2));

function linear(x: Float32Array, weight: Float32Array, bias: Float32Array): Float32Array {
  const out = new Float32Array(bias.length),
    n = x.length;
  for (let i = 0; i < out.length; i++) {
    let sum = bias[i]!;
    for (let j = 0; j < n; j++) sum += weight[i * n + j]! * x[j]!;
    out[i] = sum;
  }
  return out;
}

export interface Taste {
  /** Log-odds that the person likes each film. This is what may be said out loud. */
  honest: Float32Array;
}

/** The same two parts as src/page_taste.py: a small network and the labels viewers wrote. */
export class Model {
  private readonly table = new Map<string, Float32Array | Int8Array | Uint16Array | Uint32Array>();
  readonly doubt: Float32Array;

  constructor(private readonly data: SiteData) {
    const kinds = { int8: Int8Array, uint16: Uint16Array, uint32: Uint32Array, float32: Float32Array };
    for (const [name, { at, shape, type }] of Object.entries(data.header.layout)) {
      this.table.set(
        name,
        new kinds[type](
          data.model,
          at,
          shape.reduce((a, b) => a * b, 1),
        ),
      );
    }
    this.doubt = Float32Array.from(data.films, f => DOUBT / Math.sqrt(Math.max(f.rated, 1)));
  }

  private get<T extends Float32Array | Int8Array | Uint16Array | Uint32Array = Float32Array>(name: string): T {
    const found = this.table.get(name);
    if (!found) throw new Error(`Modelde ${name} yok`);
    return found as T;
  }

  get typical(): Float32Array {
    return this.get('typical');
  }

  private person(answers: Answers): Float32Array {
    const table = this.get<Int8Array>('film_in'),
      scale = this.get('film_in_scale'),
      levels = this.get('level.weight');
    const mean = new Float32Array(WIDTH);
    for (const [row, answer] of answers) {
      const x = new Float32Array(3 * WIDTH),
        level = RATING[answer] * 2;
      for (let i = 0; i < WIDTH; i++) {
        const film = table[row * WIDTH + i]! * scale[row]!,
          felt = levels[level * WIDTH + i]!;
        x[i] = film;
        x[WIDTH + i] = felt;
        x[2 * WIDTH + i] = film * felt;
      }
      const hidden = linear(x, this.get('mix.0.weight'), this.get('mix.0.bias')).map(gelu);
      linear(hidden, this.get('mix.2.weight'), this.get('mix.2.bias')).forEach((v, i) => {
        mean[i]! += v / answers.size;
      });
    }
    const average = mean.reduce((a, b) => a + b, 0) / WIDTH;
    const spread = Math.sqrt(mean.reduce((a, b) => a + (b - average) ** 2, 0) / WIDTH + 1e-5);
    const gain = this.get('person.0.weight'),
      shift = this.get('person.0.bias');
    const normal = mean.map((v, i) => ((v - average) / spread) * gain[i]! + shift[i]!);
    return linear(linear(normal, this.get('person.2.weight'), this.get('person.2.bias')).map(gelu), this.get('person.4.weight'), this.get('person.4.bias'));
  }

  /** Liked films pull towards their labels, disliked films push away. */
  private labels(answers: Answers): Float32Array {
    const ratings = [...answers.values()].map(a => RATING[a]);
    const mean = (ratings.reduce((a, b) => a + b, 0) + 5 * 3.5) / (ratings.length + 5);
    const profile = new Float32Array(65536);
    for (const [row, answer] of answers)
      this.eachLabel(row, (column, value) => {
        profile[column]! += value * (RATING[answer] - mean);
      });
    const length = Math.hypot(...profile.filter(v => v !== 0)) || 1;
    return profile.map(v => v / length);
  }

  private eachLabel(row: number, visit: (column: number, value: number) => void): void {
    const start = this.get<Uint32Array>('tag_start'),
      column = this.get<Uint16Array>('tag_column'),
      value = this.get<Uint16Array>('tag_value');
    for (let i = start[row]!; i < start[row + 1]!; i++) visit(column[i]!, value[i]! / 65535);
  }

  /** How alike two films are in the words viewers use for them, for every film at once. */
  similar(row: number): Float32Array {
    const profile = new Float32Array(65536);
    this.eachLabel(row, (column, value) => {
      profile[column] = value;
    });
    return this.against(profile);
  }

  private against(profile: Float32Array): Float32Array {
    return Float32Array.from(this.data.films, (_, row) => {
      let sum = 0;
      this.eachLabel(row, (column, value) => {
        sum += value * profile[column]!;
      });
      return sum;
    });
  }

  taste(answers: Answers): Taste {
    if (!answers.size) throw new Error('Hiç cevap yok');
    const person = this.person(answers),
      labels = this.against(this.labels(answers));
    const table = this.get<Int8Array>('film_out'),
      scale = this.get('film_out_scale'),
      bias = this.get('film_bias');
    const { tags, net, start } = this.data.header.coefficients;
    return {
      honest: Float32Array.from(this.data.films, (_, row) => {
        let fit = 0;
        for (let i = 0; i < WIDTH; i++) fit += table[row * WIDTH + i]! * person[i]!;
        return start + tags * labels[row]! + net * (fit * scale[row]! + bias[row]! + person[WIDTH]!);
      }),
    };
  }

  /** Ranking is careful about films few people rated: log of the chance that everybody likes it. */
  together(tastes: Taste[]): Float32Array {
    return Float32Array.from(this.data.films, (_, row) => tastes.reduce((sum, t) => sum - Math.log1p(Math.exp(-(t.honest[row]! - this.doubt[row]!))), 0));
  }
}

export const chance = (taste: Taste, row: number): number => sigmoid(taste.honest[row]!);
