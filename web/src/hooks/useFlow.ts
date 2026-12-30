import { useEffect, useReducer, type Dispatch } from 'react';
import { emptyFlow, flowReducer, type Action } from '../lib/flow';
import { readInvite } from '../lib/invite';
import type { Flow, Step } from '../types/flow';

export function useFlow(): { flow: Flow; step: Step; dispatch: Dispatch<Action> } {
  const [flow, dispatch] = useReducer(flowReducer, null, () => emptyFlow(readInvite(location.hash)));
  const step = flow.steps.at(-1)!;

  // The answers in an invitation should not stay in the address bar, where they would be shared again by accident.
  useEffect(() => {
    if (location.hash) history.replaceState(null, '', location.pathname);
  }, []);

  // A phone's own back gesture should go one screen back, not leave the garden.
  const depth = flow.steps.length;
  useEffect(() => {
    if (depth > 1) history.pushState({ depth }, '');
    const onBack = (): void => dispatch({ type: 'back' });
    window.addEventListener('popstate', onBack);
    return () => window.removeEventListener('popstate', onBack);
  }, [depth]);

  return { flow, step, dispatch };
}
