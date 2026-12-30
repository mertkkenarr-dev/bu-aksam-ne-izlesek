import { useMemo, type Dispatch } from 'react';
import { BulbString } from '../components/BulbString';
import { FilmBoard } from '../components/FilmBoard';
import { FilmSearch } from '../components/FilmSearch';
import { Headline } from '../components/Headline';
import { Shell } from '../components/Shell';
import { ask } from '../engine/client';
import type { Film } from '../lib/data';
import type { Action } from '../lib/flow';
import { GENRE_NAMES } from '../lib/genres';
import { LETTERING, letteringOf } from '../lib/lettering';
import { GOAL, MIN_LOVED } from '../lib/people';
import type { Flow } from '../types/flow';

interface Props {
  flow: Flow;
  who: number;
  round: number;
  films: Film[];
  byId: Map<number, Film>;
  dispatch: Dispatch<Action>;
}

function progress(lit: number): string {
  if (lit === 0) return 'İzleyip sevdiğin filmlere dokun, yansınlar.';
  if (lit < MIN_LOVED) return `${lit} film yandı. Öneri için ${MIN_LOVED - lit} tane daha.`;
  return lit < GOAL ? `${lit} film yandı, bu yeter. ${GOAL} olursa seni daha iyi tanırım.` : `${lit} film yandı. Bahçe aydınlandı.`;
}

export function Wall({ flow, who, round, films, byId, dispatch }: Props) {
  const person = flow.people[who]!,
    genre = person.genres[round]!,
    wall = person.walls[genre] ?? [],
    next = person.genres[round + 1];
  const missing = MIN_LOVED - person.loved.length;
  // Films found by searching hang nowhere, so they get a row of their own.
  const elsewhere = useMemo(() => person.loved.filter(id => !Object.values(person.walls).some(w => w.includes(id))), [person.loved, person.walls]);

  const tap = (id: number): void => {
    const lighting = !person.loved.includes(id);
    dispatch({ type: 'love', who, id });
    if (lighting)
      ask('near', { id }).then(
        near => dispatch({ type: 'near', who, genre, near, films }),
        (error: unknown) => console.warn('Benzer film getirilemedi', error),
      );
  };
  const forward = (): void => {
    if (next) {
      if (!person.walls[next]) dispatch({ type: 'deal', who, genre: next, films });
      dispatch({ type: 'go', step: { name: 'wall', who, round: round + 1 } });
    } else dispatch({ type: 'go', step: { name: 'nope', who } });
  };
  const button = next ? `Sıradaki duvar: ${GENRE_NAMES[next].toLocaleLowerCase('tr')}` : missing > 0 ? `${missing} film daha yak` : 'Devam et';

  return (
    <Shell
      onBack={() => dispatch({ type: 'back' })}
      action={
        <button className="button" disabled={!next && missing > 0} onClick={forward}>
          {button}
        </button>
      }
    >
      <header className="wall-head">
        <BulbString lit={person.loved.length} who={who} />
        <Headline>{GENRE_NAMES[genre]} duvarı</Headline>
        <p className="hint" aria-live="polite">
          {progress(person.loved.length)}
        </p>
      </header>
      <div className="wall">
        {wall.map((id, i) => {
          const film = byId.get(id)!;
          return <FilmBoard key={id} film={film} lettering={LETTERING[genre]} on={person.loved.includes(id)} who={who} order={i} onTap={() => tap(id)} />;
        })}
      </div>
      <div className="wall-foot">
        <button type="button" className="link" onClick={() => dispatch({ type: 'deal', who, genre, films })}>
          Bunları izlemedim, başka film as
        </button>
        <FilmSearch films={films} loved={person.loved} onAdd={tap} />
      </div>
      {elsewhere.length > 0 && (
        <section aria-label="Yaktığın diğer filmler" className="wall wall-extra">
          {elsewhere.map((id, i) => (
            <FilmBoard key={id} film={byId.get(id)!} lettering={letteringOf(byId.get(id)!)} on who={who} order={i} onTap={() => tap(id)} />
          ))}
        </section>
      )}
    </Shell>
  );
}
