import type { Flow, Person, Step } from '../types/flow';
import type { Film } from './data';
import { NO_WISHES, type Wishes } from './filters';
import type { Genre } from './genres';
import { MAX_GENRES, MAX_NOPE, newPerson } from './people';
import { bringCloser, dealWall } from './wall';

export type Action =
  | { type: 'open'; people: 1 | 2 }
  | { type: 'go'; step: Step }
  | { type: 'back' }
  | { type: 'home' }
  | { type: 'name'; who: number; name: string }
  | { type: 'genre'; who: number; genre: Genre }
  | { type: 'deal'; who: number; genre: Genre; films: Film[] }
  | { type: 'love'; who: number; id: number }
  | { type: 'near'; who: number; genre: Genre; near: number[]; films: Film[] }
  | { type: 'nope'; who: number; id: number }
  | { type: 'wish'; wishes: Partial<Wishes> }
  | { type: 'again'; people: Person[] };

export const emptyFlow = (invitedBy: Person | null): Flow => ({
  steps: [{ name: 'start' }],
  people: invitedBy ? [invitedBy, newPerson('')] : [],
  wishes: NO_WISHES,
  invited: invitedBy !== null,
});

const without = <T>(list: T[], item: T): T[] => list.filter(x => x !== item);
const toggle = <T>(list: T[], item: T, most = Infinity): T[] => (list.includes(item) ? without(list, item) : list.length < most ? [...list, item] : list);

function change(flow: Flow, who: number, edit: (person: Person) => Partial<Person>): Flow {
  return { ...flow, people: flow.people.map((p, i) => (i === who ? { ...p, ...edit(p) } : p)) };
}

export function flowReducer(flow: Flow, action: Action): Flow {
  switch (action.type) {
    case 'open':
      return {
        ...flow,
        steps: [...flow.steps, { name: 'names', people: action.people }],
        people: Array.from({ length: action.people }, (_, i) => flow.people[i] ?? newPerson('')),
      };
    case 'go':
      return { ...flow, steps: [...flow.steps, action.step] };
    case 'back':
      return flow.steps.length > 1 ? { ...flow, steps: flow.steps.slice(0, -1) } : flow;
    case 'home':
      return emptyFlow(null);
    case 'name':
      return change(flow, action.who, () => ({ name: action.name.slice(0, 24) }));
    case 'genre':
      return change(flow, action.who, p => ({ genres: toggle(p.genres, action.genre, MAX_GENRES) }));
    case 'deal':
      return change(flow, action.who, p => {
        const ids = dealWall(action.films, p.shown, action.genre).map(f => f.id);
        return ids.length ? { walls: { ...p.walls, [action.genre]: ids }, shown: [...p.shown, ...ids] } : {};
      });
    case 'love':
      return change(flow, action.who, p => ({
        loved: toggle(p.loved, action.id),
        nope: without(p.nope, action.id),
        shown: p.shown.includes(action.id) ? p.shown : [...p.shown, action.id],
      }));
    case 'near':
      return change(flow, action.who, p => {
        const { wall, arrivals } = bringCloser(action.films, p.walls[action.genre] ?? [], p.loved, p.shown, new Set(p.arrived), action.near, action.genre);
        return { walls: { ...p.walls, [action.genre]: wall }, shown: [...p.shown, ...arrivals], arrived: [...p.arrived, ...arrivals] };
      });
    case 'nope':
      return change(flow, action.who, p => ({ nope: toggle(p.nope, action.id, MAX_NOPE), loved: without(p.loved, action.id) }));
    case 'wish':
      return { ...flow, wishes: { ...flow.wishes, ...action.wishes } };
    case 'again':
      return { ...flow, people: action.people, steps: [{ name: 'start' }, { name: 'tonight' }] };
  }
}
