import { useState, type Dispatch } from 'react';
import { Chair } from '../components/Chair';
import { FilmBoard } from '../components/FilmBoard';
import { Headline } from '../components/Headline';
import { Perde } from '../components/Perde';
import { Shell } from '../components/Shell';
import type { Film } from '../lib/data';
import type { Action } from '../lib/flow';
import { questions, verdict } from '../lib/guess';
import { letteringOf } from '../lib/lettering';
import type { Flow, Person } from '../types/flow';

/** The party round: it changes nothing in the recommendation, and says so. */
export function Guess({ flow, byId, dispatch }: { flow: Flow; byId: Map<number, Film>; dispatch: Dispatch<Action> }) {
  const [list] = useState(() => questions(flow.people as [Person, Person], byId, flow.invited ? [1] : [0, 1]));
  const [answers, setAnswers] = useState<number[]>([]);
  const [turn, setTurn] = useState(0);
  const question = list[turn],
    answer = answers[turn],
    right = answers.filter((a, i) => a === list[i]!.right).length;
  const skip = (): void => dispatch({ type: 'go', step: { name: 'tonight' } });
  const back = (): void => dispatch({ type: 'back' });

  if (!question) {
    return (
      <Shell
        onBack={back}
        action={
          <button className="button" onClick={skip}>
            Bu akşama geç
          </button>
        }
      >
        <Perde tall>
          <Headline>
            {list.length} soruda {right} doğru.
          </Headline>
          <p className="says">{verdict(right, list.length)}</p>
        </Perde>
        <div className="chairs">
          <Chair who={0} />
          <Chair who={1} />
        </div>
      </Shell>
    );
  }
  const guesser = flow.people[question.guesser]!.name,
    about = flow.people[question.about]!.name;
  const result =
    answer === undefined ? 'Üçü de onun duvarındaydı, birini yaktı.' : answer === question.right ? 'Bildin.' : `Bilemedin. Doğrusu: ${byId.get(question.right)!.title}.`;
  return (
    <Shell
      onBack={back}
      action={
        answer === undefined ? (
          <button className="button button-quiet" onClick={skip}>
            Tahmin turunu atla
          </button>
        ) : (
          <button className="button" onClick={() => setTurn(turn + 1)}>
            {turn + 1 < list.length ? 'Sıradaki soru' : 'Sonucu gör'}
          </button>
        )
      }
    >
      <Headline key={turn}>
        {guesser ? `${guesser}, sence hangisini yaktı?` : question.guesser === 0 || flow.invited ? 'Sence hangisini yaktı?' : 'Sıra diğerinde: sence hangisini yaktı?'}
      </Headline>
      <p className="hint" aria-live="polite">
        {about && answer === undefined ? `Üçü de ${about} için asılmıştı, biri yandı.` : result}
      </p>
      <div className="wall wall-three">
        {question.options.map((id, i) => {
          const film = byId.get(id)!,
            shown = answer !== undefined;
          return (
            <FilmBoard
              key={id}
              film={film}
              lettering={letteringOf(film)}
              on={shown && id === question.right}
              dim={shown && id === answer && id !== question.right}
              who={question.about}
              order={i}
              onTap={() => {
                if (!shown) setAnswers([...answers, id]);
              }}
            />
          );
        })}
      </div>
      <p className="fine">
        Soru {turn + 1} / {list.length}. Bu tur eğlence için, öneriyi değiştirmez.
      </p>
    </Shell>
  );
}
