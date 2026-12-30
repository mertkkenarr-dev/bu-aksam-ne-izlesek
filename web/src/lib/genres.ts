/** The order is the bit order written by src/export_site.py. */
export const GENRES = [
  'Comedy',
  'Drama',
  'Romance',
  'Thriller',
  'Action',
  'Sci-Fi',
  'Crime',
  'Horror',
  'Adventure',
  'Fantasy',
  'Mystery',
  'Animation',
  'Children',
  'War',
  'Musical',
  'Documentary',
  'Western',
  'Film-Noir',
] as const;
export type Genre = (typeof GENRES)[number];

export const GENRE_NAMES: Record<Genre, string> = {
  Comedy: 'Komedi',
  Drama: 'Dram',
  Romance: 'Romantik',
  Thriller: 'Gerilim',
  Action: 'Aksiyon',
  'Sci-Fi': 'Bilim kurgu',
  Crime: 'Suç',
  Horror: 'Korku',
  Adventure: 'Macera',
  Fantasy: 'Fantastik',
  Mystery: 'Gizem',
  Animation: 'Animasyon',
  Children: 'Aile',
  War: 'Savaş',
  Musical: 'Müzikal',
  Documentary: 'Belgesel',
  Western: 'Western',
  'Film-Noir': 'Kara film',
};

export const hasGenre = (film: { genres: number }, genre: Genre): boolean => ((film.genres >> GENRES.indexOf(genre)) & 1) === 1;
export const genresOf = (film: { genres: number }): Genre[] => GENRES.filter(g => hasGenre(film, g));
