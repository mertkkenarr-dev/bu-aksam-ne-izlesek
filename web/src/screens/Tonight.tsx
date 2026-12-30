import type { Dispatch } from 'react';
import { Choices } from '../components/Choices';
import { Headline } from '../components/Headline';
import { MoreWishes } from '../components/MoreWishes';
import { Shell } from '../components/Shell';
import { useCount } from '../hooks/useCount';
import { MOODS, type Wishes } from '../lib/filters';
import type { Action } from '../lib/flow';
import { dropWish, MOOD_TEXT, wishText } from '../lib/wishText';
import { capital, thousands } from '../lib/words';
import type { Flow } from '../types/flow';

const FEW = 40;
type Ease = 'noTears' | 'happy' | 'easy' | 'notSlow' | 'explore';
const EASE: [Ease, string][] = [
  ['easy', 'Kafa yormasın'],
  ['noTears', 'Ağlatmasın'],
  ['happy', 'Mutlu bitsin'],
  ['notSlow', 'Ağır akmasın'],
  ['explore', 'Az bilinen olsun'],
];

export function Tonight({ flow, seen, onShow, dispatch }: { flow: Flow; seen: number[]; onShow: () => void; dispatch: Dispatch<Action> }) {
  const { wishes, people } = flow,
    left = useCount(people, seen, wishes),
    advice = left && left.left < FEW ? left.without[0] : undefined;
  const wish = (part: Partial<Wishes>): void => dispatch({ type: 'wish', wishes: part });
  const flip = <T,>(list: T[], item: T): T[] => (list.includes(item) ? list.filter(x => x !== item) : [...list, item]);
  return (
    <Shell
      onBack={() => dispatch({ type: 'back' })}
      action={
        <>
          <p className="left" aria-live="polite">
            {left && (left.left ? `${thousands(left.left)} film uyuyor.` : 'Bu şartlara uyan film kalmadı.')}{' '}
            {advice && (
              <button type="button" className="link" onClick={() => wish(dropWish(advice[0], wishes))}>
                {capital(wishText(advice[0]))} kaldır, {thousands(advice[1])} olsun
              </button>
            )}
          </p>
          <button className="button" disabled={left?.left === 0} onClick={onShow}>
            Işıkları söndür
          </button>
        </>
      }
    >
      <Headline>Peki ya bu akşam?</Headline>
      <p className="hint">
        {people.length === 1 ? 'Canın bir şey çekmiyorsa boş bırak, zevkine göre seçeyim.' : 'Canınız bir şey çekmiyorsa boş bırakın, zevkinize göre seçeyim.'}
      </p>
      <Choices title="Film ne yapsın?" options={MOODS.map(m => [m, MOOD_TEXT[m]] as const)} chosen={wishes.moods} onToggle={m => wish({ moods: flip(wishes.moods, m) })} />
      <Choices title="Nasıl geçsin?" options={EASE} chosen={EASE.map(([key]) => key).filter(key => wishes[key])} onToggle={key => wish({ [key]: !wishes[key] })} />
      <MoreWishes wishes={wishes} wish={wish} />
    </Shell>
  );
}
