import type { ReactNode } from 'react';

/** The white cloth: the only bright surface in the garden. Everything the site says to people is shown on it. */
export function Perde({ children, tall = false }: { children: ReactNode; tall?: boolean }) {
  return (
    <div className={tall ? 'perde perde-tall' : 'perde'}>
      <div className="perde-cloth">{children}</div>
    </div>
  );
}
