import { useEffect, useState, type Dispatch } from 'react';
import { BulbString } from '../components/BulbString';
import { Headline } from '../components/Headline';
import { Perde } from '../components/Perde';
import { Shell } from '../components/Shell';
import { ask } from '../engine/client';
import type { Film } from '../lib/data';
import type { Action } from '../lib/flow';
import { questions } from '../lib/guess';
import { inviteLink } from '../lib/invite';
import type { Flow } from '../types/flow';

type Sent = 'no' | 'copied' | 'manual';

export function Portrait({ flow, who, byId, dispatch }: { flow: Flow; who: number; byId: Map<number, Film>; dispatch: Dispatch<Action> }) {
  const person = flow.people[who]!,
    waiting = flow.people.length === 2 && who === 0,
    partner = flow.people[1]?.name;
  const [says, setSays] = useState('');
  const [sent, setSent] = useState<Sent>('no');
  useEffect(() => {
    let current = true;
    ask('portrait', { loved: person.loved }).then(
      i => {
        if (current) setSays(i.you);
      },
      (error: unknown) => {
        console.warn('Zevk cümlesi yazılamadı', error);
        if (current) setSays('Filmlerini aldım.');
      },
    );
    return () => {
      current = false;
    };
  }, [person.loved]);

  const send = async (): Promise<void> => {
    const url = inviteLink(person);
    try {
      if (navigator.share) await navigator.share({ title: 'Bu akşam ne izlesek?', text: 'Sana yer ayırdım. Sevdiğin filmleri yak, bu akşamın filmini bulalım.', url });
      else {
        await navigator.clipboard.writeText(url);
        setSent('copied');
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') return;
      setSent('manual');
    }
  };
  const forward = (): void => {
    if (waiting) {
      dispatch({ type: 'go', step: { name: 'genres', who: 1 } });
      return;
    }
    const [a, b] = flow.people;
    const playable = a && b && questions([a, b], byId, flow.invited ? [1] : [0, 1]).length > 0;
    dispatch({ type: 'go', step: { name: playable ? 'guess' : 'tonight' } });
  };

  return (
    <Shell
      onBack={() => dispatch({ type: 'back' })}
      action={
        <button className="button" onClick={forward}>
          {waiting ? 'Telefonu verdim' : 'Devam et'}
        </button>
      }
    >
      <BulbString lit={person.loved.length} who={who} />
      <Perde>
        <Headline>{person.name || 'Seni tanıdım'}</Headline>
        <p className="says" aria-live="polite">
          {says || ' '}
        </p>
      </Perde>
      {waiting && (
        <section className="handover">
          <h2 className="ask">{partner ? `Şimdi sıra: ${partner}` : 'Şimdi sıra yanındakinde'}</h2>
          <p>Telefonu ver, o da kendi filmlerini yaksın. Seninkileri görmeyecek.</p>
          <button type="button" className="link" onClick={() => void send()}>
            Yanımda değil, bağlantı gönder
          </button>
          {sent === 'copied' && <p role="status">Bağlantı kopyalandı. Gönderdiğin kişi filmi kendi telefonunda görecek.</p>}
          {sent === 'manual' && (
            <label className="manual">
              Kopyalanamadı, bağlantıyı buradan al
              <input readOnly value={inviteLink(person)} onFocus={e => e.target.select()} />
            </label>
          )}
        </section>
      )}
    </Shell>
  );
}
