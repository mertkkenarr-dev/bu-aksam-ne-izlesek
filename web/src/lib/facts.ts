import type { Film } from './data';
import { isTearful } from './filters';
import { listed } from './words';

/** The sentences above a recommendation, as in src/insight.py: each states something counted from the answers. */
export type Kind =
  'shared' | 'bridge' | 'two_tastes' | 'years' | 'fame' | 'alike' | 'one_clear' | 'director' | 'one_film' | 'genres' | 'same_genre' | 'far' | 'own' | 'genre' | 'plain';
export interface Insight {
  kind: Kind;
  you: string;
  film?: string;
  warning?: string;
  traits: string[];
}
export type Choose = (options: string[]) => string;

const ERA_GAP = 14,
  OLD = 1995,
  NEW = 2010,
  FAMOUS = 30_000,
  HIDDEN = 8_000,
  GAP = 0.2,
  LONG = 150;

const median = (values: number[]): number => {
  const v = [...values].sort((a, b) => a - b),
    m = v.length >> 1;
  return v.length % 2 ? v[m]! : (v[m - 1]! + v[m]!) / 2;
};
/** What is left when no pattern stands out: small facts that are still about these two people only. */
export function smallFact(loved: [Film[], Film[]], common: Film[], choose: Choose): Insight {
  const director = loved[0].find(f => f.director && loved[1].some(g => g.director === f.director && g !== f))?.director;
  if (director) return { kind: 'director', traits: [], you: `Farklı filmler seçmişsiniz ama ikinizin listesinde de aynı yönetmen var: ${director}.` };
  if (common.length === 1) return { kind: 'one_film', traits: [], you: `Tek ortak filminiz ${common[0]!.turkish ?? common[0]!.title}. Fena bir başlangıç değil.` };
  const hours = Math.round([...new Set(loved.flat())].reduce((sum, f) => sum + (f.minutes ?? 0), 0) / 60);
  return {
    kind: 'plain',
    traits: [],
    you: choose([`İkiniz de her telden seçmişsiniz. Yaktığınız filmler toplam ${hours} saat ediyor.`, 'Listeleriniz tek bir kalıba sığmıyor. İkinizin de seveceği filmi aradık.']),
  };
}

export function years(loved: Film[][], film: Film, choose: Choose): Insight | null {
  if (loved.some(l => l.length < 5)) return null;
  const [a, b] = loved.map(l => median(l.map(f => f.year))) as [number, number],
    every = loved.flat();
  const early = Math.round(Math.min(a, b)),
    late = Math.round(Math.max(a, b)),
    gap = Math.floor(Math.abs(a - b));
  if (gap >= ERA_GAP)
    return {
      kind: 'years',
      traits: [],
      film: film.year > early && film.year < late ? `Bu film tam arada: ${film.year}.` : undefined,
      you: choose([`Aranızda film olarak ${gap} yıl var: birinizin seçtikleri çok daha eski.`, `Birinizin filmleri ${early} civarından, diğerinizinkiler ${late} civarından.`]),
    };
  if (every.filter(f => f.year >= NEW).length / every.length > 0.8 && film.year < 2000)
    return { kind: 'years', traits: [], you: 'İkiniz de hep yeni filmleri seçmişsiniz.', film: `Bu akşam ${film.year} yılına bir istisna yapın.` };
  if (every.filter(f => f.year < OLD).length / every.length > 0.8 && film.year < OLD)
    return { kind: 'years', traits: [], you: `İkiniz de eski filmcisiniz: seçtiklerinizin çoğu ${OLD} öncesinden.`, film: 'Bu da öyle.' };
  return null;
}

export function fame(loved: Film[][], choose: Choose): Insight | null {
  if (loved.some(l => l.length < 5)) return null;
  const middle = loved.map(l => median(l.map(f => f.rated)));
  if (Math.min(...middle) < HIDDEN && Math.max(...middle) > FAMOUS)
    return {
      kind: 'fame',
      traits: [],
      you: choose(['Biriniz herkesin bildiği filmleri seçmiş, diğeriniz kimseye anlatamadıklarını.', 'Biriniz gişenin, diğeriniz kıyıda köşede kalmış filmlerin peşinde.']),
    };
  if (Math.max(...middle) < HIDDEN) return { kind: 'fame', traits: [], you: 'İkiniz de herkesin bilmediği filmleri seçmişsiniz. Size kolay film beğendirmek zor.' };
  return null;
}

export function warning(chances: number[], film: Film): string | undefined {
  const pair = chances.length === 2,
    long = film.minutes ?? 0;
  if (pair && Math.abs(chances[0]! - chances[1]!) >= GAP) return 'Dürüst olalım: biriniz bunu diğerinden daha çok sevecek.';
  if (long >= LONG)
    return `Uzun film: ${listed(
      [`${Math.floor(long / 60)} saat`, `${long % 60} dakika`].filter(p => !p.startsWith('0')),
      ' ',
    )}.${pair ? ' Erken başlayın.' : ''}`;
  if (film.slow) return pair ? 'Ağır akıyor. Yorgunsanız başka akşama.' : 'Ağır akıyor. Yorgunsan başka akşama.';
  return isTearful(film) ? `Ağlatabilir, ${pair ? 'haberiniz' : 'haberin'} olsun.` : undefined;
}
