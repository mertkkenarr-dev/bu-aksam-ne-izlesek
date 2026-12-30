import type { Film } from '../lib/data';
import type { Left, Wishes } from '../lib/filters';
import type { Insight } from '../lib/insight';

export interface Liking {
  loved: number[];
  nope: number[];
}
export interface Pick {
  id: number;
  chances: number[];
  /** 0 known by everybody, 1 lesser known, 2 discovery. */
  level: number;
  line?: string;
  warning?: string;
}
export interface Offer {
  you: string;
  picks: Pick[];
}

export interface Calls {
  load: { ask: Record<string, never>; reply: Film[] };
  near: { ask: { id: number }; reply: number[] };
  portrait: { ask: { loved: number[] }; reply: Insight };
  count: { ask: { people: Liking[]; seen: number[]; wishes: Wishes }; reply: Left };
  recommend: { ask: { people: Liking[]; seen: number[]; wishes: Wishes; keep: (number | null)[] }; reply: Offer };
}
export type CallName = keyof Calls;
export type Request = { [K in CallName]: { key: number; name: K; ask: Calls[K]['ask'] } }[CallName];
export type Reply = { key: number; ok: true; reply: unknown } | { key: number; ok: false; message: string };
