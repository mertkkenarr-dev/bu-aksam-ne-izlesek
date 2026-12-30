/** The folding wooden chair of every open-air cinema, seen from the row behind. */
export function Chair({ who }: { who: number }) {
  return (
    <svg className={`chair who-${who}`} viewBox="0 0 96 112" aria-hidden="true">
      <path d="M14 6l5 100M82 6l-5 100" className="chair-post" />
      <path d="M13 12q35-6 70 0l-1 13q-34-6-68 0z" className="chair-slat" />
      <path d="M15 33q33-6 66 0l-1 12q-32-6-64 0z" className="chair-slat" />
      <path d="M10 64h76l4 10H6z" className="chair-slat" />
      <path d="M22 76l50 30M74 76L24 106" className="chair-leg" />
    </svg>
  );
}
