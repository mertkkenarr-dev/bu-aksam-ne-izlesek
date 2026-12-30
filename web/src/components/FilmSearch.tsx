import { useId, useState } from 'react';
import type { Film } from '../lib/data';
import { search } from '../lib/wall';

/** For the film that is on the tip of the tongue but not on the wall. */
export function FilmSearch({ films, loved, onAdd }: { films: Film[]; loved: number[]; onAdd: (id: number) => void }) {
  const [text, setText] = useState(''),
    id = useId();
  const found = search(films, text).filter(f => !loved.includes(f.id));
  return (
    <div className="search">
      <label htmlFor={id}>Aklındaki film duvarda yok mu?</label>
      <input id={id} type="search" value={text} placeholder="Adını yaz" autoComplete="off" onChange={e => setText(e.target.value)} />
      {text.trim().length > 1 && (
        <ul className="search-list">
          {found.map(f => (
            <li key={f.id}>
              <button
                type="button"
                onClick={() => {
                  onAdd(f.id);
                  setText('');
                }}
              >
                {f.title} <span>{f.year}</span>
              </button>
            </li>
          ))}
          {!found.length && <li className="search-none">Listemizde yok. 2023 sonrası filmler henüz eklenmedi.</li>}
        </ul>
      )}
    </div>
  );
}
