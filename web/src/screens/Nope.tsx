import { useState, type Dispatch } from 'react';
import { FilmBoard } from '../components/FilmBoard';
import { Headline } from '../components/Headline';
import { Shell } from '../components/Shell';
import type { Film } from '../lib/data';
import type { Action } from '../lib/flow';
import { letteringOf } from '../lib/lettering';
import { MAX_NOPE } from '../lib/people';
import { outsiders } from '../lib/wall';
import type { Flow } from '../types/flow';

export function Nope({ flow, who, films, dispatch }: { flow: Flow; who: number; films: Film[]; dispatch: Dispatch<Action> }) {
  const person = flow.people[who]!;
  const [six] = useState(() => outsiders(films, person.shown, person.genres));
  return (
    <Shell
      onBack={() => dispatch({ type: 'back' })}
      action={
        <button className="button" onClick={() => dispatch({ type: 'go', step: { name: 'portrait', who } })}>
          {person.nope.length ? 'Bunları indir' : 'Hiçbiri, devam et'}
        </button>
      }
    >
      <Headline>İzleyip sevmediğin var mı?</Headline>
      <p className="hint">Varsa en fazla {MAX_NOPE} tanesine dokun. Neyi sevmediğini bilmek de işe yarıyor.</p>
      <div className="wall">
        {six.map((film, i) => (
          <FilmBoard
            key={film.id}
            film={film}
            lettering={letteringOf(film)}
            on={false}
            dim={person.nope.includes(film.id)}
            who={who}
            order={i}
            onTap={() => dispatch({ type: 'nope', who, id: film.id })}
          />
        ))}
      </div>
    </Shell>
  );
}
