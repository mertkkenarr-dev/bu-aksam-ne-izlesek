import { useEffect, useRef, type ReactNode } from 'react';

/** Takes the focus when a screen opens, so that a screen reader starts from the new question. */
export function Headline({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    window.scrollTo(0, 0);
    ref.current?.focus({ preventScroll: true });
  }, []);
  return (
    <h1 className="headline" ref={ref} tabIndex={-1}>
      {children}
    </h1>
  );
}
