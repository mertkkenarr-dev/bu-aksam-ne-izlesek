import type { Film } from '../lib/data';
import { shortTitle, sizeOf } from '../lib/lettering';

interface Props {
  film: Film;
  lettering: string;
  on: boolean;
  who: number;
  order: number;
  dim?: boolean;
  onTap: () => void;
}

export function FilmBoard({ film, lettering, on, who, order, dim = false, onTap }: Props) {
  const title = shortTitle(film.title);
  return (
    <button type="button" className={`board who-${who} cut-${order % 4}${on ? ' board-lit' : ''}${dim ? ' board-out' : ''}`} aria-pressed={on || dim} onClick={onTap}>
      <span className={`board-title font-${lettering} size-${sizeOf(title)}`}>{title}</span>
      <span className="board-note">{film.turkish && film.turkish !== film.title ? `${shortTitle(film.turkish)}, ${film.year}` : film.year}</span>
    </button>
  );
}
