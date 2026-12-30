import type { Film } from './data';
import { letteringOf } from './lettering';

const W = 1080,
  H = 1350,
  NIGHT = '#0d3a3d',
  LIME = '#e8f1ec',
  BULB = '#ffc857',
  INK = '#0c2f32';

function wrap(pen: CanvasRenderingContext2D, text: string, width: number): string[] {
  const lines: string[] = [];
  let line = '';
  for (const word of text.split(' ')) {
    const longer = line ? `${line} ${word}` : word;
    if (line && pen.measureText(longer).width > width) {
      lines.push(line);
      line = word;
    } else line = longer;
  }
  return [...lines, line];
}

/** A picture of the screen to keep or send; drawn here so that nothing has to be uploaded. */
export async function drawTicket(film: Film, says: string, names: string): Promise<Blob> {
  await document.fonts.ready;
  const canvas = Object.assign(document.createElement('canvas'), { width: W, height: H }),
    pen = canvas.getContext('2d');
  if (!pen) throw new Error('Tarayıcı resim çizemedi');
  pen.fillStyle = NIGHT;
  pen.fillRect(0, 0, W, H);
  const probe = Object.assign(document.createElement('span'), { className: `font-${letteringOf(film)}`, hidden: true });
  document.body.append(probe);
  const { fontFamily, fontWeight, fontStyle } = getComputedStyle(probe);
  probe.remove();

  pen.strokeStyle = LIME;
  pen.lineWidth = 3;
  pen.beginPath();
  pen.moveTo(0, 70);
  pen.quadraticCurveTo(W / 2, 190, W, 70);
  pen.stroke();
  pen.fillStyle = BULB;
  for (let i = 0; i < 9; i++) {
    const t = (i + 0.5) / 9;
    pen.beginPath();
    pen.arc(t * W, 70 + 240 * t * (1 - t) + 24, 17, 0, 7);
    pen.fill();
  }
  pen.fillStyle = LIME;
  pen.beginPath();
  pen.moveTo(64, 236);
  pen.lineTo(W - 60, 224);
  pen.lineTo(W - 66, 1090);
  pen.lineTo(70, 1102);
  pen.fill();

  pen.fillStyle = INK;
  pen.textAlign = 'center';
  let size = 132,
    lines: string[];
  do {
    size -= 6;
    pen.font = `${fontStyle} ${fontWeight} ${size}px ${fontFamily}`;
    lines = wrap(pen, film.title, 820);
  } while (size > 48 && (lines.length > 3 || lines.some(l => pen.measureText(l).width > 820)));
  let y = 350 + size * 0.6;
  for (const line of lines) {
    pen.fillText(line, W / 2, y);
    y += size * 1.05;
  }
  pen.font = '500 38px "Familjen Grotesk Variable"';
  pen.fillText([film.turkish, String(film.year)].filter(Boolean).join(', '), W / 2, y);
  y += 100;
  pen.font = '500 42px "Familjen Grotesk Variable"';
  for (const line of wrap(pen, says, 780)) {
    pen.fillText(line, W / 2, y);
    y += 56;
  }

  pen.fillStyle = LIME;
  pen.font = '700 56px "Sansita Swashed"';
  pen.fillText('Bu akşam ne izlesek?', W / 2, 1210);
  pen.font = '500 34px "Familjen Grotesk Variable"';
  pen.fillText([names, new Date().toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })].filter(Boolean).join(', '), W / 2, 1270);
  return new Promise((done, fail) => canvas.toBlob(blob => (blob ? done(blob) : fail(new Error('Resim hazırlanamadı'))), 'image/png'));
}

export async function giveTicket(blob: Blob): Promise<void> {
  const file = new File([blob], 'bu-aksamin-filmi.png', { type: 'image/png' });
  if (matchMedia('(pointer: coarse)').matches && navigator.canShare?.({ files: [file] })) {
    await navigator.share({ files: [file] });
    return;
  }
  const url = URL.createObjectURL(blob);
  Object.assign(document.createElement('a'), { href: url, download: file.name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
