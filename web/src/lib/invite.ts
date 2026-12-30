import { z } from 'zod';
import { newPerson } from './people';
import type { Person } from '../types/flow';

const shape = z.object({ n: z.string().max(24), l: z.array(z.number().int()).min(1).max(60), d: z.array(z.number().int()).max(4), s: z.array(z.number().int()).max(80) });
const KEY = '#davet=';

/** The answers travel after the #, which browsers never send to a server. */
export function inviteLink(person: Person): string {
  const text = JSON.stringify({ n: person.name, l: person.loved, d: person.nope, s: person.shown.slice(0, 80) });
  const code = btoa(String.fromCharCode(...new TextEncoder().encode(text)))
    .replaceAll('+', '-')
    .replaceAll('/', '_')
    .replaceAll('=', '');
  return `${location.origin}${location.pathname}${KEY}${code}`;
}

export function readInvite(hash: string): Person | null {
  if (!hash.startsWith(KEY)) return null;
  try {
    const bytes = Uint8Array.from(atob(hash.slice(KEY.length).replaceAll('-', '+').replaceAll('_', '/')), c => c.charCodeAt(0));
    const { n, l, d, s } = shape.parse(JSON.parse(new TextDecoder().decode(bytes)));
    return { ...newPerson(n), loved: l, nope: d, shown: s };
  } catch (error) {
    console.warn('Davet bağlantısı okunamadı', error);
    return null;
  }
}
