import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  base: './',
  plugins: [react()],
  server: { port: 5195 },
  worker: { format: 'es' },
  build: { assetsInlineLimit: 0 },
  test: { environment: 'node' },
});
