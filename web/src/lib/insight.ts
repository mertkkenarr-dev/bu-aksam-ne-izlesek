import type { Film, SiteData } from './data';
import { Evidence, has, TRAITS } from './evidence';
import { fame, smallFact, warning, years, type Choose, type Insight } from './facts';
import { GENRES, type Genre } from './genres';
import { shareInWords } from './words';

export type { Insight } from './facts';

const GENRE_WORDS: Record<Genre, string> = {
  Comedy: 'komedi',
  Drama: 'dram',
  Romance: 'romantik film',
  Thriller: 'gerilim',
  Action: 'aksiyon',
  'Sci-Fi': 'bilim kurgu',
  Crime: 'suç filmi',
  Horror: 'korku',
  Adventure: 'macera',
  Fantasy: 'fantastik film',
  Mystery: 'gizem filmi',
  Animation: 'animasyon',
  Children: 'aile filmi',
  War: 'savaş filmi',
  Musical: 'müzikal',
  Documentary: 'belgesel',
  Western: 'western',
  'Film-Noir': 'kara film',
};

/** The sentences above a recommendation: each states something counted from the answers. */
export class Teller {
  private readonly found: Evidence;

  constructor(
    private readonly data: SiteData,
    typical: Float32Array,
  ) {
    this.found = new Evidence(data, typical);
  }

  /** `honest`: log-odds per person for every film. */
  tell(loved: Film[][], honest: Float32Array[], film: Film): Insight {
    const seed = [...loved.flat().map(f => f.id), film.id].reduce((a, b) => (a * 31 + b) >>> 0, 7);
    // The same answers always get the same wording; different answers vary it.
    const choose = (options: string[]): string => options[(seed >>> 3) % options.length]!;
    const result = loved.length === 1 ? this.one(loved[0]!, film, choose) : this.two(loved as [Film[], Film[]], honest as [Float32Array, Float32Array], film, choose);
    const caution = warning(
      honest.map(h => 1 / (1 + Math.exp(-h[film.row]!))),
      film,
    );
    return caution ? { ...result, warning: caution } : result;
  }

  private two(loved: [Film[], Film[]], honest: [Float32Array, Float32Array], film: Film, choose: Choose): Insight {
    const common = loved[0].filter(f => loved[1].includes(f)),
      shared = this.found.shared(...loved);
    const genres = [this.found.mainGenre(loved[0]), this.found.mainGenre(loved[1])] as const;
    const words = genres[0] && genres[1] && genres[0] !== genres[1] ? [GENRE_WORDS[genres[0]], GENRE_WORDS[genres[1]]] : null;
    if (shared.length) return this.meeting(loved, shared, common.length, words, film, choose);

    const own = [this.found.own(loved[0]), this.found.own(loved[1])] as const;
    const bridge = own[0].flatMap(a => own[1].map(b => [a, b] as const)).find(([a, b]) => a !== b && this.found.link(a, film) && this.found.link(b, film));
    const name = (i: number): string => TRAITS[i]!.films,
      key = (i: number): string => TRAITS[i]!.key;
    if (bridge)
      return {
        kind: 'bridge',
        you: `Biriniz ${name(bridge[0])} filmleri seviyor, diğeriniz ${name(bridge[1])} filmleri.`,
        film: choose(['Bu film ikisini birden yapıyor.', 'Az film ikisini birden yapar, bu yapıyor.']),
        traits: bridge.map(key),
      };
    const [a, b] = [own[0][0], own[1][0]];
    if (a !== undefined && b !== undefined && a !== b) {
      const side = [a, b].find(i => this.found.link(i, film));
      return {
        kind: 'two_tastes',
        traits: [key(a), key(b)],
        film: side === undefined ? undefined : `Bu akşam terazi ${name(side)} filmlerden yana.`,
        you: choose([
          `Biriniz ${name(a)} filmlerin peşinde, diğeriniz ${name(b)} filmlerin.`,
          `Bir yanda ${name(a)} filmler, bir yanda ${name(b)} filmler. Bu akşam ortada buluşun.`,
        ]),
      };
    }
    const fact = years(loved, film, choose) ?? fame(loved, choose);
    if (fact) return fact;
    const close = this.found.closeness(...honest),
      [far, near] = this.data.header.closeness as [number, number];
    if (close >= near)
      return {
        kind: 'alike',
        traits: [],
        you: choose([
          'Zevkleriniz, rastgele eşlediğimiz on çiftin dokuzundan daha yakın. Kumandayı kimin tuttuğu fark etmez.',
          'Film konusunda neredeyse aynı kişisiniz. Kavga edecekseniz başka konu bulun.',
        ]),
      };
    const one = a ?? b;
    if (one !== undefined)
      return {
        kind: 'one_clear',
        traits: [key(one)],
        film: this.found.link(one, film) ? `Bu akşam terazi ${name(one)} filmlerden yana.` : undefined,
        you: choose([
          `Birinizin zevki çok belli: ${name(one)} filmler. Diğeriniz her telden çalıyor.`,
          `Biriniz ${name(one)} filmlerin peşinde, diğerinizin ne seçeceği belli olmaz.`,
        ]),
      };
    if (words)
      return {
        kind: 'genres',
        traits: [],
        you: `Biriniz ${words[0]}, diğeriniz ${words[1]} seçmiş. İkinizi de küstürmeyecek bir film aradık.`,
        film: genres.every(g => g && (film.genres >> GENRES.indexOf(g)) & 1) ? 'Bu film ikisinden de biraz taşıyor.' : undefined,
      };
    if (genres[0] && genres[0] === genres[1])
      return { kind: 'same_genre', traits: [], you: `İkinizin de gönlü ${GENRE_WORDS[genres[0]]} tarafında. Şanslısınız, bu her çifte nasip olmaz.` };
    if (close <= far)
      return {
        kind: 'far',
        traits: [],
        you: choose([
          'Zevkleriniz, rastgele eşlediğimiz on çiftin sekizinden daha uzak. Yine de aynı koltuktasınız.',
          'Film konusunda zıt kutuplarsınız. İkinizin de seveceği filmi bulmak bizim işimiz.',
        ]),
      };
    return smallFact(loved, common, choose);
  }

  private meeting(loved: [Film[], Film[]], shared: number[], common: number, genres: string[] | null, film: Film, choose: Choose): Insight {
    const i = this.found.best(shared, film),
      what = TRAITS[i]!.films,
      both = loved.flat();
    const mine = shareInWords(both.filter(f => has(f, i)).length / both.length),
      others = shareInWords(this.data.header.usualTraits[i]!);
    const options = genres
      ? [`Biriniz daha çok ${genres[0]} seçmiş, diğeriniz ${genres[1]}. Ama ikiniz de ${what} filmlerde buluşuyorsunuz.`]
      : common === 0
        ? [`Tek bir ortak filminiz yok. Ama ikiniz de ${what} filmler seçmişsiniz.`, `Listelerinizde aynı film hiç yok, aynı huy var: ${what} filmler.`]
        : common >= 2
          ? [`${common} ortak filminiz var ama asıl ortak noktanız başka: ${what} filmler.`]
          : [`İkinizi buluşturan şey: ${what} filmler.`];
    if (mine !== others) options.push(`İkiniz de ${what} filmlere düşkünsünüz. Sizin seçtiklerinizin ${mine} böyle, başkalarının sevdiklerinin ${others}.`);
    return { kind: 'shared', you: choose(options), film: this.found.link(i, film), traits: [TRAITS[i]!.key] };
  }

  /** One person's taste; without a film it is the short portrait after the wall. */
  one(loved: Film[], film: Film | null, choose: Choose = o => o[0]!): Insight {
    const own = this.found.own(loved);
    if (own.length) {
      const i = film ? this.found.best(own, film) : own[0]!,
        count = loved.filter(f => has(f, i)).length,
        what = TRAITS[i]!.films;
      return {
        kind: 'own',
        traits: [TRAITS[i]!.key],
        film: film ? this.found.link(i, film) : undefined,
        you: choose([
          `Seçtiğin ${loved.length} filmin ${count} tanesinin ortak yanı var: ${what} filmler.`,
          `Fark ettin mi, ${what} filmlere düşkünsün. Seçtiklerinin ${count} tanesi böyle.`,
        ]),
      };
    }
    const directors = Map.groupBy(
        loved.filter(f => f.director),
        f => f.director!,
      ),
      top = [...directors].sort((a, b) => b[1].length - a[1].length)[0];
    if (top && top[1].length >= 3) return { kind: 'director', traits: [], you: `Seçtiklerinin ${top[1].length} tanesi aynı yönetmenden: ${top[0]}.` };
    const genre = this.found.mainGenre(loved);
    if (genre) return { kind: 'genre', traits: [], you: `Gönlün ${GENRE_WORDS[genre]} tarafında, bunu saklayamamışsın.` };
    const made = loved.map(f => f.year),
      first = Math.min(...made),
      last = Math.max(...made);
    if (last - first >= 30) return { kind: 'years', traits: [], you: `Tek bir türe sığmıyorsun. Seçtiklerin ${first} yılından ${last} yılına uzanıyor.` };
    return { kind: 'plain', traits: [], you: 'Tek bir türe sığmıyorsun, seçtiklerin her yerden.' };
  }
}
