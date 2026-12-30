import type { CSSProperties } from 'react';
import type { Film } from '../lib/data';
import { letteringOf, shortTitle } from '../lib/lettering';

/** The longest word decides the size, so that a name fills its place on the cloth without breaking. */
export function FilmTitle({ film, level }: { film: Film; level: 1 | 2 }) {
  const title = shortTitle(film.title),
    Tag = `h${level}` as const;
  const style = { '--letters': Math.max(6, ...title.split(/[\s-]/).map(w => w.length)), '--most': title.length > 24 ? '2.25rem' : '4rem' } as CSSProperties;
  return (
    <Tag className={`feature font-${letteringOf(film)}`} style={style}>
      {title}
    </Tag>
  );
}
