import { SENSITIVE, type Wishes } from '../lib/filters';
import { GENRE_NAMES, GENRES } from '../lib/genres';
import { AVOID_TEXT } from '../lib/wishText';
import { Choices } from './Choices';

type Pick = readonly (readonly [number, string])[];
const MINUTES: Pick = [
    [100, '1 sa 40 dk'],
    [125, '2 saat civarı'],
    [150, '2,5 saat'],
  ],
  SINCE: Pick = [
    [0, 'Hepsi olur'],
    [1970, '1970 sonrası'],
    [1990, '1990 sonrası'],
    [2000, '2000 sonrası'],
    [2010, '2010 sonrası'],
  ],
  STARS: Pick = [
    [3.5, '3,5 ve üstü'],
    [3.8, '3,8 ve üstü'],
    [4, '4 ve üstü'],
  ];
const flip = <T,>(list: T[], item: T): T[] => (list.includes(item) ? list.filter(x => x !== item) : [...list, item]);
const asText = (options: Pick): [string, string][] => options.map(([value, text]) => [String(value), text]);

/** Folded away, because most evenings do not need it. */
export function MoreWishes({ wishes, wish }: { wishes: Wishes; wish: (part: Partial<Wishes>) => void }) {
  const one =
    (key: 'minutes' | 'stars' | 'since', empty: number) =>
    (value: string): void =>
      wish({ [key]: wishes[key] === Number(value) ? empty : Number(value) });
  return (
    <details className="more">
      <summary>Daha fazla şart</summary>
      <Choices
        title="Bunlar olmasın"
        note="Bu bilgi eksik olabilir. Sizin için önemliyse ayrıca bakın."
        options={SENSITIVE.map(s => [s, AVOID_TEXT[s]] as const)}
        chosen={wishes.avoid}
        onToggle={s => wish({ avoid: flip(wishes.avoid, s) })}
      />
      <Choices title="En fazla ne kadar sürsün?" options={asText(MINUTES)} chosen={[String(wishes.minutes)]} onToggle={one('minutes', 0)} />
      <Choices title="Hangi yıllardan?" options={asText(SINCE)} chosen={[String(wishes.since)]} onToggle={one('since', 1970)} />
      <Choices title="İzleyici puanı (5 üzerinden)" options={asText(STARS)} chosen={[String(wishes.stars)]} onToggle={one('stars', 0)} />
      <Choices
        title="Dili"
        options={[
          ['english', 'İngilizce'],
          ['other', 'İngilizce dışında'],
        ]}
        chosen={wishes.language ? [wishes.language] : []}
        onToggle={l => wish({ language: wishes.language === l ? '' : l })}
      />
      <Choices
        title="Şu türlerden olsun"
        options={GENRES.map(g => [g, GENRE_NAMES[g]] as const)}
        chosen={wishes.genres}
        onToggle={g => wish({ genres: flip(wishes.genres, g), notGenres: wishes.notGenres.filter(x => x !== g) })}
      />
      <Choices
        title="Şu türlerden olmasın"
        options={GENRES.map(g => [g, GENRE_NAMES[g]] as const)}
        chosen={wishes.notGenres}
        onToggle={g => wish({ notGenres: flip(wishes.notGenres, g), genres: wishes.genres.filter(x => x !== g) })}
      />
    </details>
  );
}
