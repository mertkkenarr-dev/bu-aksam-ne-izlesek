import { useEffect, useState } from 'react';
import { ask } from '../engine/client';
import type { Left, Wishes } from '../lib/filters';
import type { Person } from '../types/flow';

/** How many films are left for these wishes; null until the first answer arrives. */
export function useCount(people: Person[], seen: number[], wishes: Wishes): Left | null {
  const [left, setLeft] = useState<Left | null>(null);
  useEffect(() => {
    let current = true;
    ask('count', { people: people.map(({ loved, nope }) => ({ loved, nope })), seen, wishes }).then(
      answer => {
        if (current) setLeft(answer);
      },
      (error: unknown) => console.warn('Film sayısı alınamadı', error),
    );
    return () => {
      current = false;
    };
  }, [people, seen, wishes]);
  return left;
}
