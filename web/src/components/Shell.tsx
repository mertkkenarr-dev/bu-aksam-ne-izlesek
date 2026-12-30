import type { ReactNode } from 'react';
import { About } from './About';

/** The wall of the garden with the way back at the top and one main action at the bottom. */
export function Shell({ children, action, onBack }: { children: ReactNode; action?: ReactNode; onBack?: () => void }) {
  return (
    <main className="page">
      <nav className="top">
        {onBack ? (
          <button type="button" className="link" onClick={onBack}>
            Geri
          </button>
        ) : (
          <span />
        )}
        <About />
      </nav>
      {children}
      {action && <div className="action">{action}</div>}
    </main>
  );
}
