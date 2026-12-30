import type { Person } from '../types/flow';
import type { Film } from './data';

/** "Which of these did your partner light up?" One right film, two that hung on the same person's walls and stayed dark. */
export interface Question {
  guesser: number;
  about: number;
  right: number;
  options: number[];
}

export function questions(people: [Person, Person], films: Map<number, Film>, guessers: number[], perPerson = 2, random: () => number = Math.random): Question[] {
  const shuffle = <T>(items: T[]): T[] =>
    items
      .map(v => [random(), v] as const)
      .sort((a, b) => a[0] - b[0])
      .map(([, v]) => v);
  const list: Question[] = [];
  for (let round = 0; round < perPerson; round++)
    for (const guesser of guessers) {
      const about = 1 - guesser,
        other = people[about]!,
        used = new Set(list.flatMap(q => q.options));
      const right = shuffle(other.loved.filter(id => !used.has(id) && !people[guesser]!.loved.includes(id)))[0];
      if (right === undefined) continue;
      const fame = films.get(right)?.rated ?? 0;
      // Equally famous wrong answers, otherwise the best-known film would always be the right guess.
      const wrong = shuffle(other.shown.filter(id => id !== right && !other.loved.includes(id) && !used.has(id)))
        .sort((a, b) => Math.abs(Math.log((films.get(a)?.rated ?? 1) / fame)) - Math.abs(Math.log((films.get(b)?.rated ?? 1) / fame)))
        .slice(0, 2);
      if (wrong.length === 2) list.push({ guesser, about, right, options: shuffle([right, ...wrong]) });
    }
  return list;
}

export function verdict(right: number, total: number): string {
  if (right === total) return 'Birbirinizi ezbere biliyorsunuz.';
  if (right / total >= 0.5) return 'Fena değil. Konuşacak birkaç film kalmış.';
  return right === 0 ? 'Hiç tutmadı. Bu akşam birbirinizi de tanıyacaksınız.' : 'Birbirinizden sakladığınız filmler var.';
}
