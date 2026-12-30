import type { Mood, Sensitive, WishKey, Wishes } from './filters';
import { NO_WISHES } from './filters';

export const MOOD_TEXT: Record<Mood, string> = {
  funny: 'Güldürsün',
  warm: 'İç ısıtsın',
  romantic: 'Romantik olsun',
  exciting: 'Heyecanlandırsın',
  tense: 'Gersin',
  scary: 'Korkutsun',
  thoughtful: 'Düşündürsün',
};
export const AVOID_TEXT: Record<Sensitive, string> = {
  gore: 'Kanlı şiddet',
  sex: 'Cinsellik',
  sexual_violence: 'Cinsel saldırı',
  suicide: 'İntihar',
  child_animal_harm: 'Çocuğa ya da hayvana zarar',
};

const KEY_TEXT: Record<string, string> = {
  moods: 'his şartını',
  noTears: '"ağlatmasın" şartını',
  happy: '"mutlu bitsin" şartını',
  easy: '"kolay izlensin" şartını',
  genres: 'tür şartını',
  notGenres: 'istemediğin türleri',
  stars: 'puan şartını',
  minutes: 'süre şartını',
  language: 'dil şartını',
  since: 'yıl şartını',
  explore: '"az bilinen olsun" şartını',
};
export const wishText = (key: WishKey): string => KEY_TEXT[key] ?? `"${AVOID_TEXT[key.slice(6) as Sensitive].toLocaleLowerCase('tr')} olmasın" şartını`;

/** What to change so that this one wish disappears. */
export function dropWish(key: WishKey, wishes: Wishes): Partial<Wishes> {
  if (key.startsWith('avoid:')) return { avoid: wishes.avoid.filter(a => `avoid:${a}` !== key) };
  if (key === 'since') return { since: 0 };
  const field = key as Exclude<WishKey, `avoid:${Sensitive}`>;
  return { [field]: NO_WISHES[field] };
}
