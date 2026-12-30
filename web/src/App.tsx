import { useMemo, type ReactNode } from 'react';
import { Headline } from './components/Headline';
import { Perde } from './components/Perde';
import { Shell } from './components/Shell';
import { useFilms } from './hooks/useFilms';
import { useFlow } from './hooks/useFlow';
import { useOffer } from './hooks/useOffer';
import { onlyKnown } from './lib/people';
import { writeLast } from './lib/storage';
import { Genres } from './screens/Genres';
import { Guess } from './screens/Guess';
import { Names } from './screens/Names';
import { Nope } from './screens/Nope';
import { Portrait } from './screens/Portrait';
import { Reveal } from './screens/Reveal';
import { Start } from './screens/Start';
import { Tonight } from './screens/Tonight';
import { Wall } from './screens/Wall';

export function App() {
  const [films, reload] = useFilms();
  const { flow: raw, step, dispatch } = useFlow();
  const flow = useMemo(() => (films.status === 'success' ? { ...raw, people: onlyKnown(raw.people, films.byId) } : raw), [raw, films]);
  const offer = useOffer();

  const show = (): void => {
    writeLast(flow.invited ? [...flow.people].reverse() : flow.people);
    offer.find(flow.people, flow.wishes);
  };
  const back = (): void => dispatch({ type: 'back' });

  const screen = (): ReactNode => {
    if (step.name === 'start') return <Start flow={flow} dispatch={dispatch} />;
    if (step.name === 'names') return <Names flow={flow} dispatch={dispatch} />;
    // The first two screens need no films, so they never wait for the download.
    if (films.status === 'loading')
      return (
        <Shell onBack={back}>
          <Perde tall>
            <p className="says" role="status">
              Filmler asılıyor
            </p>
          </Perde>
        </Shell>
      );
    if (films.status === 'error') {
      return (
        <Shell
          onBack={back}
          action={
            <button className="button" onClick={reload}>
              Yeniden dene
            </button>
          }
        >
          <Perde tall>
            <Headline>Filmler gelmedi.</Headline>
            <p>{films.message}. Bağlantını kontrol edip yeniden dene.</p>
          </Perde>
        </Shell>
      );
    }
    const common = { flow, dispatch },
      list = films.films,
      { byId } = films;
    switch (step.name) {
      case 'genres':
        return <Genres {...common} who={step.who} films={list} />;
      case 'wall':
        return <Wall {...common} who={step.who} round={step.round} films={list} byId={byId} />;
      case 'nope':
        return <Nope {...common} who={step.who} films={list} />;
      case 'portrait':
        return <Portrait {...common} who={step.who} byId={byId} />;
      case 'guess':
        return <Guess {...common} byId={byId} />;
      case 'tonight':
        return (
          <Tonight
            {...common}
            seen={offer.seen}
            onShow={() => {
              show();
              dispatch({ type: 'go', step: { name: 'reveal' } });
            }}
          />
        );
      case 'reveal':
        return <Reveal {...common} offer={offer} byId={byId} onShow={show} />;
    }
  };
  // Without a key per screen, React would reuse the wall of one person for the next.
  return (
    <div className="garden" data-step={step.name} key={JSON.stringify(step)}>
      {screen()}
    </div>
  );
}
