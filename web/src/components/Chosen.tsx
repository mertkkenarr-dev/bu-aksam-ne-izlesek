import { useState } from 'react';
import type { Pick } from '../engine/protocol';
import type { Film } from '../lib/data';
import { chanceText, factsOf, genreText, trailerLink, wikipediaLink } from '../lib/filmText';
import { drawTicket, giveTicket } from '../lib/ticket';
import type { Person } from '../types/flow';
import { FilmTitle } from './FilmTitle';
import { Perde } from './Perde';

/** The film they settled on has the whole cloth to itself. */
export function Chosen({ film, pick, says, people, me }: { film: Film; pick: Pick; says: string; people: Person[]; me: number }) {
  const [problem, setProblem] = useState(''),
    wikipedia = wikipediaLink(film);
  const names = people
    .map(p => p.name)
    .filter(Boolean)
    .join(' ve ');
  const keep = async (): Promise<void> => {
    try {
      await giveTicket(await drawTicket(film, says, names));
      setProblem('');
    } catch (error) {
      if (!(error instanceof DOMException && error.name === 'AbortError')) setProblem('Resim hazırlanamadı. Ekran görüntüsü alabilirsin.');
    }
  };
  return (
    <div className="premiere premiere-quick">
      <Perde tall>
        <div className="chosen">
          <p className="says">Bu akşamın filmi</p>
          <FilmTitle film={film} level={1} />
          <p>{[factsOf(film), film.director].filter(Boolean).join(', ')}</p>
          <p>{genreText(film)}</p>
          {pick.warning && <p className="because">{pick.warning}</p>}
          <p className="fine">{chanceText(pick, people, me)}</p>
        </div>
      </Perde>
      <div className="feature-links">
        <a className="button" target="_blank" rel="noreferrer" href={trailerLink(film)}>
          Fragmanını aç
        </a>
        <button type="button" className="button button-quiet" onClick={() => void keep()}>
          Perdeyi resim olarak kaydet
        </button>
        {wikipedia && (
          <a className="link" target="_blank" rel="noreferrer" href={wikipedia}>
            Vikipedi (İngilizce)
          </a>
        )}
      </div>
      {problem && <p role="alert">{problem}</p>}
    </div>
  );
}
