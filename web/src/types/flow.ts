import type { Wishes } from '../lib/filters';
import type { Genre } from '../lib/genres';

export interface Person {
  name: string;
  genres: Genre[];
  loved: number[];
  nope: number[];
  shown: number[];
  arrived: number[];
  walls: Partial<Record<Genre, number[]>>;
}

export type Step =
  | { name: 'start' }
  | { name: 'names'; people: 1 | 2 }
  | { name: 'genres'; who: number }
  | { name: 'wall'; who: number; round: number }
  | { name: 'nope'; who: number }
  | { name: 'portrait'; who: number }
  | { name: 'guess' }
  | { name: 'tonight' }
  | { name: 'reveal' };

export interface Flow {
  steps: Step[];
  people: Person[];
  wishes: Wishes;
  invited: boolean;
}
