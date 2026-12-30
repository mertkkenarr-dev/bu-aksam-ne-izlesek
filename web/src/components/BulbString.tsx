import { GOAL } from '../lib/people';

const WIDTH = 720,
  SAG = 26;
const hang = (i: number, n: number): { x: number; y: number } => {
  const t = (i + 0.5) / n;
  return { x: t * WIDTH, y: 10 + SAG * 4 * t * (1 - t) };
};

/** The string over the entrance: all lit, nothing to count. */
export const Garland = () => (
  <div aria-hidden="true">
    <BulbString lit={GOAL} who={0} />
  </div>
);

/** One bulb per loved film. The cable has room for the goal and grows when somebody loves more than that. */
export function BulbString({ lit, who }: { lit: number; who: number }) {
  const sockets = Math.max(GOAL, lit);
  return (
    <svg className={`bulbs who-${who}`} viewBox={`0 0 ${WIDTH} 72`} role="img" aria-label={`${lit} ampul yanıyor, hedef ${GOAL}`}>
      <path d={`M0 10 Q ${WIDTH / 2} ${10 + SAG * 2} ${WIDTH} 10`} className="cable" />
      {Array.from({ length: sockets }, (_, i) => {
        const { x, y } = hang(i, sockets);
        return (
          <g key={i} transform={`translate(${x} ${y})`} className={i < lit ? 'bulb bulb-lit' : 'bulb'}>
            <rect x="-4" y="-2" width="8" height="10" className="socket" />
            <path d="M0 8c7 3 10 8 10 13a10 10 0 0 1-20 0c0-5 3-10 10-13z" className="glass" />
          </g>
        );
      })}
    </svg>
  );
}
