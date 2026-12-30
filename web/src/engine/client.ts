import type { CallName, Calls, Reply } from './protocol';

const waiting = new Map<number, { done: (value: never) => void; fail: (error: Error) => void }>();
let worker: Worker | null = null,
  last = 0;

function start(): Worker {
  const fresh = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module', name: document.baseURI });
  fresh.onmessage = ({ data }: MessageEvent<Reply>) => {
    const call = waiting.get(data.key);
    waiting.delete(data.key);
    if (data.ok) call?.done(data.reply as never);
    else call?.fail(new Error(data.message));
  };
  fresh.onerror = event => {
    for (const { fail } of waiting.values()) fail(new Error(event.message || 'Model çalışmadı'));
    waiting.clear();
    worker = null;
  };
  return fresh;
}

/** The model runs beside the page, so taps never wait for arithmetic. */
export function ask<K extends CallName>(name: K, question: Calls[K]['ask']): Promise<Calls[K]['reply']> {
  worker ??= start();
  const key = ++last;
  return new Promise((done, fail) => {
    waiting.set(key, { done, fail });
    worker!.postMessage({ key, name, ask: question });
  });
}
