import type { Dispatch } from 'react';
import { Garland } from '../components/BulbString';
import { Chair } from '../components/Chair';
import { Headline } from '../components/Headline';
import { Perde } from '../components/Perde';
import { Shell } from '../components/Shell';
import type { Action } from '../lib/flow';
import { readLast } from '../lib/storage';
import type { Flow } from '../types/flow';

export function Start({ flow, dispatch }: { flow: Flow; dispatch: Dispatch<Action> }) {
  if (flow.invited) {
    const host = flow.people[0]?.name;
    return (
      <Shell
        action={
          <button className="button" onClick={() => dispatch({ type: 'go', step: { name: 'genres', who: 1 } })}>
            Yerime otur
          </button>
        }
      >
        <Garland />
        <Perde tall>
          <Headline>{host ? `${host} sana yer ayırdı.` : 'Sana yer ayrıldı.'}</Headline>
          <p>Bu akşam birlikte film izleyeceksiniz. O filmlerini yaktı, sıra sende.</p>
        </Perde>
        <div className="chairs">
          <Chair who={0} />
          <Chair who={1} />
        </div>
      </Shell>
    );
  }
  const last = readLast();
  return (
    <Shell>
      <Garland />
      <Perde tall>
        <Headline>Bu akşam ne izlesek?</Headline>
        <p>Sevdiğin birkaç filmi yak. Işıklar sönsün, bu akşamın filmi perdeye düşsün.</p>
      </Perde>
      <section aria-labelledby="chairs">
        <h2 id="chairs" className="ask">
          Kaç sandalye açalım?
        </h2>
        <div className="seats">
          <button type="button" className="seat" onClick={() => dispatch({ type: 'open', people: 1 })}>
            <span className="chairs">
              <Chair who={0} />
            </span>
            Tek başıma
          </button>
          <button type="button" className="seat" onClick={() => dispatch({ type: 'open', people: 2 })}>
            <span className="chairs">
              <Chair who={0} />
              <Chair who={1} />
            </span>
            İkimiz
          </button>
        </div>
        {last.length > 0 && (
          <button type="button" className="link again" onClick={() => dispatch({ type: 'again', people: last })}>
            Geçen seferki filmlerle devam et{last.every(p => p.name) ? ` (${last.map(p => p.name).join(' ve ')})` : ''}
          </button>
        )}
      </section>
    </Shell>
  );
}
