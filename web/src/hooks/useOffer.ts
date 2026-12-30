import { useCallback, useState } from 'react';
import { ask } from '../engine/client';
import type { Offer } from '../engine/protocol';
import type { Wishes } from '../lib/filters';
import { readSeen, writeSeen } from '../lib/storage';
import type { Person } from '../types/flow';

export type OfferState =
  { status: 'idle' } | { status: 'loading' } | { status: 'empty' } | { status: 'error'; message: string } | { status: 'success'; offer: Offer; busy: boolean };

export interface OfferTools {
  state: OfferState;
  seen: number[];
  /** Three new films. */
  find: (people: Person[], wishes: Wishes) => void;
  /** Another film in one place; the other two stay. */
  replace: (people: Person[], wishes: Wishes, place: number) => void;
  forget: () => void;
}

const request = (people: Person[], wishes: Wishes, keep: (number | null)[]): Promise<Offer> =>
  ask('recommend', { people: people.map(({ loved, nope }) => ({ loved, nope })), seen: readSeen(), wishes, keep });

export function useOffer(): OfferTools {
  const [state, setState] = useState<OfferState>({ status: 'idle' });
  const [seen, setSeen] = useState(readSeen);

  const show = useCallback((offer: Offer) => {
    // A film that was offered once never comes back by itself.
    const next = [...new Set([...readSeen(), ...offer.picks.map(p => p.id)])];
    writeSeen(next);
    setSeen(next);
    setState(offer.picks.length ? { status: 'success', offer, busy: false } : { status: 'empty' });
  }, []);
  const fail = useCallback((error: Error) => setState({ status: 'error', message: error.message }), []);

  const find = useCallback(
    (people: Person[], wishes: Wishes) => {
      setState({ status: 'loading' });
      request(people, wishes, [null, null, null]).then(show, fail);
    },
    [show, fail],
  );

  const replace = (people: Person[], wishes: Wishes, place: number): void => {
    if (state.status !== 'success' || state.busy) return;
    const { offer } = state;
    setState({ ...state, busy: true });
    request(
      people,
      wishes,
      offer.picks.map((p, i) => (i === place ? null : p.id)),
    ).then(next => show({ ...next, you: offer.you }), fail);
  };

  const forget = (): void => {
    writeSeen([]);
    setSeen([]);
  };
  return { state, seen, find, replace, forget };
}
