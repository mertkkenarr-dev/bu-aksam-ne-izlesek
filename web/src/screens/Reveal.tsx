import { useState, type Dispatch } from 'react';
import { Chair } from '../components/Chair';
import { Chosen } from '../components/Chosen';
import { Perde } from '../components/Perde';
import { Shell } from '../components/Shell';
import { Triple } from '../components/Triple';
import type { OfferTools } from '../hooks/useOffer';
import type { Film } from '../lib/data';
import type { Action } from '../lib/flow';
import type { Flow } from '../types/flow';

interface Props {
  flow: Flow;
  offer: OfferTools;
  byId: Map<number, Film>;
  dispatch: Dispatch<Action>;
  onShow: () => void;
}

export function Reveal({ flow, offer, byId, dispatch, onShow }: Props) {
  const [chosen, setChosen] = useState<number | null>(null);
  const [round, setRound] = useState(0);
  const [touched, setTouched] = useState(false);
  const { state } = offer,
    me = flow.invited ? 1 : 0;
  const back = (): void => dispatch({ type: 'back' });
  const again = (): void => {
    setChosen(null);
    setTouched(false);
    setRound(round + 1);
    window.scrollTo(0, 0);
    onShow();
  };

  if (state.status === 'idle' || state.status === 'loading') {
    return (
      <Shell>
        <Perde tall>
          <p className="says" role="status">
            Makine ısınıyor
          </p>
        </Perde>
      </Shell>
    );
  }
  if (state.status === 'error') {
    return (
      <Shell
        onBack={back}
        action={
          <button className="button" onClick={again}>
            Yeniden dene
          </button>
        }
      >
        <Perde tall>
          <h1 className="headline">Film takıldı.</h1>
          <p>{state.message}. Yeniden denemek çoğu zaman düzeltir.</p>
        </Perde>
      </Shell>
    );
  }
  if (state.status === 'empty') {
    return (
      <Shell
        onBack={back}
        action={
          <button className="button" onClick={back}>
            Şartları değiştir
          </button>
        }
      >
        <Perde tall>
          <h1 className="headline">Gösterecek film kalmadı.</h1>
          <p>Şartları azalt ya da daha önce önerilenleri yeniden listeye al.</p>
        </Perde>
        <button
          type="button"
          className="link"
          onClick={() => {
            offer.forget();
            again();
          }}
        >
          Önerilenleri yeniden göster
        </button>
      </Shell>
    );
  }

  const pick = state.offer.picks.find(p => p.id === chosen);
  const choose = (id: number | null): void => {
    setChosen(id);
    setTouched(true);
    window.scrollTo(0, 0);
  };
  const swap = (place: number): void => {
    setTouched(true);
    offer.replace(flow.people, flow.wishes, place);
  };
  const action = pick ? (
    <button className="button button-quiet" onClick={() => choose(null)}>
      Üç filme geri dön
    </button>
  ) : (
    <button className="button" disabled={state.busy} onClick={again}>
      Üçünü de değiştir
    </button>
  );
  return (
    <Shell onBack={pick ? () => choose(null) : back} action={action}>
      {pick ? (
        <Chosen film={byId.get(pick.id)!} pick={pick} says={state.offer.you} people={flow.people} me={me} />
      ) : (
        <Triple key={round} offer={state.offer} byId={byId} people={flow.people} me={me} busy={state.busy} still={touched} onChoose={choose} onSeen={swap} />
      )}
      <div className="chairs chairs-hall">
        {flow.people.map((_, who) => (
          <Chair key={who} who={who} />
        ))}
      </div>
      <button type="button" className="link home" onClick={() => dispatch({ type: 'home' })}>
        Baştan başla
      </button>
    </Shell>
  );
}
