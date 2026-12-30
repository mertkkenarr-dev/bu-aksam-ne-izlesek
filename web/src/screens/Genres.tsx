import type { Dispatch } from 'react';
import { Headline } from '../components/Headline';
import { Shell } from '../components/Shell';
import type { Film } from '../lib/data';
import type { Action } from '../lib/flow';
import { GENRES, GENRE_NAMES } from '../lib/genres';
import { LETTERING } from '../lib/lettering';
import { MAX_GENRES } from '../lib/people';
import type { Flow } from '../types/flow';

export function Genres({ flow, who, films, dispatch }: { flow: Flow; who: number; films: Film[]; dispatch: Dispatch<Action> }) {
  const person = flow.people[who]!,
    full = person.genres.length === MAX_GENRES;
  const start = (): void => {
    const first = person.genres[0]!;
    if (!person.walls[first]) dispatch({ type: 'deal', who, genre: first, films });
    dispatch({ type: 'go', step: { name: 'wall', who, round: 0 } });
  };
  return (
    <Shell
      onBack={() => dispatch({ type: 'back' })}
      action={
        <button className="button" disabled={!person.genres.length} onClick={start}>
          {person.genres.length ? 'Duvarı göster' : 'En az bir tür seç'}
        </button>
      }
    >
      <Headline>{person.name ? `${person.name}, en çok ne izlersin?` : 'En çok ne izlersin?'}</Headline>
      <p className="hint">En fazla {MAX_GENRES} tür seç. Her tür için bir duvar dolusu film göreceksin.</p>
      <div className={`signs who-${who}`}>
        {GENRES.map(genre => {
          const on = person.genres.includes(genre);
          return (
            <button
              key={genre}
              type="button"
              className={`sign font-${LETTERING[genre]}`}
              aria-pressed={on}
              disabled={full && !on}
              onClick={() => dispatch({ type: 'genre', who, genre })}
            >
              {GENRE_NAMES[genre]}
            </button>
          );
        })}
      </div>
    </Shell>
  );
}
