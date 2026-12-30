import { useState } from 'react';
import type { Offer } from '../engine/protocol';
import type { Film } from '../lib/data';
import { chanceText, factsOf, genreText, LEVEL_TEXT, trailerLink } from '../lib/filmText';
import type { Person } from '../types/flow';
import { FilmTitle } from './FilmTitle';
import { Perde } from './Perde';

interface Props {
  offer: Offer;
  byId: Map<number, Film>;
  people: Person[];
  me: number;
  busy: boolean;
  /** The lights only go out for three new films, not when one of them is swapped. */
  still: boolean;
  onChoose: (id: number) => void;
  onSeen: (place: number) => void;
}

/** The one big moment: the lights go out, the sentence about the people comes first, then the three films one by one. */
export function Triple({ offer, byId, people, me, busy, still, onChoose, onSeen }: Props) {
  const [quick, setQuick] = useState(still);
  return (
    <div className={quick ? 'premiere premiere-quick' : 'premiere'} onClick={() => setQuick(true)}>
      <div className="beam" aria-hidden="true" />
      <Perde tall>
        <h1 className="says cue-1" role="status">
          {offer.you}
        </h1>
        <ol className={`triple triple-${offer.picks.length}`} aria-busy={busy}>
          {offer.picks.map((pick, place) => {
            const film = byId.get(pick.id)!;
            return (
              <li key={pick.id} className={`triple-film cue-${place + 2}`}>
                <FilmTitle film={film} level={2} />
                <p>{factsOf(film)}</p>
                <p>{genreText(film)}</p>
                {pick.line && <p className="because">{pick.line}</p>}
                {pick.warning && <p className="because">{pick.warning}</p>}
                <p className="fine">
                  {LEVEL_TEXT[pick.level] && `${LEVEL_TEXT[pick.level]}. `}
                  {chanceText(pick, people, me)}
                </p>
                <div className="triple-actions">
                  <button type="button" className="button button-ink" onClick={() => onChoose(pick.id)}>
                    Bunu izleyelim
                  </button>
                  <a className="link" target="_blank" rel="noreferrer" href={trailerLink(film)}>
                    Fragman
                  </a>
                  <button type="button" className="link" disabled={busy} onClick={() => onSeen(place)}>
                    İzledik, değiştir
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      </Perde>
    </div>
  );
}
