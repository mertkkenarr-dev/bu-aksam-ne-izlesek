import type { Dispatch } from 'react';
import { Chair } from '../components/Chair';
import { Headline } from '../components/Headline';
import { Shell } from '../components/Shell';
import type { Action } from '../lib/flow';
import type { Flow } from '../types/flow';

export function Names({ flow, dispatch }: { flow: Flow; dispatch: Dispatch<Action> }) {
  const pair = flow.people.length === 2;
  return (
    <Shell onBack={() => dispatch({ type: 'back' })}>
      <form
        className="names"
        onSubmit={e => {
          e.preventDefault();
          dispatch({ type: 'go', step: { name: 'genres', who: 0 } });
        }}
      >
        <Headline>{pair ? 'Kimler oturuyor?' : 'Kim oturuyor?'}</Headline>
        <div className="name-row">
          {flow.people.map((person, who) => (
            <label key={who} className={`name who-${who}`}>
              <Chair who={who} />
              <span>{pair && who === 1 ? 'Yanındakinin adı' : 'Senin adın'}</span>
              <input value={person.name} maxLength={24} autoComplete="off" onChange={e => dispatch({ type: 'name', who, name: e.target.value })} />
            </label>
          ))}
        </div>
        <p className="hint">Boş bırakabilirsin. İsimler bu telefonda kalır, yalnızca davet bağlantısı gönderirsen onda görünür.</p>
        <button className="button">Otur</button>
      </form>
    </Shell>
  );
}
