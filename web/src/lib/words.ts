/** ["a", "b", "c"] -> "a, b ve c" */
export const listed = (items: string[], last = ' ve '): string => (items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')}${last}${items.at(-1)}`);

const EVERY = ['', '', 'yarısı', 'üçte biri', 'dörtte biri', 'beşte biri', 'altıda biri', 'yedide biri', 'sekizde biri', 'dokuzda biri', 'onda biri'];

/** 0.34 -> "üçte biri", ready to follow "seçtiklerinizin" */
export function shareInWords(share: number): string {
  if (share > 0.55) return 'yarısından fazlası';
  const one = Math.max(2, Math.round(1 / Math.max(share, 0.01)));
  return EVERY[one] ?? `yalnızca %${Math.max(1, Math.round(share * 100))} kadarı`;
}

export const thousands = (n: number): string => n.toLocaleString('tr-TR');

export const capital = (text: string): string => text.replace(/\p{L}/u, first => first.toLocaleUpperCase('tr'));
