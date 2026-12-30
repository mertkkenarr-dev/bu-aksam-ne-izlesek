import type { Film } from './data';
import { genresOf, type Genre } from './genres';

/** Every genre has its own sign painter. Names match the classes in styles/lettering.css. */
export const LETTERING: Record<Genre, string> = {
  Comedy: 'bagel',
  Drama: 'newsreader',
  Romance: 'cormorant',
  Thriller: 'anton',
  Action: 'racing',
  'Sci-Fi': 'oxanium',
  Crime: 'shoulders',
  Horror: 'jolly',
  Adventure: 'sansita',
  Fantasy: 'sansita',
  Mystery: 'limelight',
  Animation: 'baloo',
  Children: 'baloo',
  War: 'shoulders',
  Musical: 'limelight',
  Documentary: 'newsreader',
  Western: 'rye',
  'Film-Noir': 'limelight',
};

// Drama comes last: it is attached to half of all films and says the least about them.
const TELLING: Genre[] = [
  'Western',
  'Film-Noir',
  'Horror',
  'Sci-Fi',
  'Animation',
  'Musical',
  'War',
  'Fantasy',
  'Mystery',
  'Crime',
  'Romance',
  'Comedy',
  'Adventure',
  'Action',
  'Thriller',
  'Documentary',
  'Children',
  'Drama',
];

export function letteringOf(film: Film): string {
  const own = genresOf(film),
    genre = TELLING.find(g => own.includes(g));
  return genre ? LETTERING[genre] : 'sansita';
}

/** Long names need smaller letters to stay on their board. */
export const sizeOf = (title: string): 's' | 'm' | 'l' => {
  const longest = Math.max(...title.split(/[\s-]/).map(w => w.length));
  return title.length > 30 || longest > 11 ? 's' : title.length > 16 || longest > 8 ? 'm' : 'l';
};

/** "Star Wars: Episode IV - A New Hope" fills a board; the part after the colon is enough only when the first part stays. */
export const shortTitle = (title: string): string => (title.length > 44 ? title.split(/: | - /)[0]! : title);
