// Builds the React UI (renderer/) into dist/renderer, which Electron loads from disk.
import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  root: path.resolve(__dirname, 'renderer'),
  base: './', // relative asset paths so file:// loading works
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'renderer/src'),
      '@assets': path.resolve(__dirname, 'assets'),
    },
  },
  build: {
    outDir: path.resolve(__dirname, 'dist/renderer'),
    emptyOutDir: true,
    chunkSizeWarningLimit: 2000, // desktop app loads from disk; bundle size is not a concern
  },
});
