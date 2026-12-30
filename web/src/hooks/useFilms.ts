import { useCallback, useEffect, useState } from 'react';
import { ask } from '../engine/client';
import type { Film } from '../lib/data';

export type FilmsState = { status: 'loading' } | { status: 'error'; message: string } | { status: 'success'; films: Film[]; byId: Map<number, Film> };

export function useFilms(): [FilmsState, () => void] {
  const [state, setState] = useState<FilmsState>({ status: 'loading' });
  const load = useCallback(() => {
    ask('load', {}).then(
      films => setState({ status: 'success', films, byId: new Map(films.map(f => [f.id, f])) }),
      (error: Error) => setState({ status: 'error', message: error.message }),
    );
  }, []);
  useEffect(load, [load]);
  return [
    state,
    () => {
      setState({ status: 'loading' });
      load();
    },
  ];
}
