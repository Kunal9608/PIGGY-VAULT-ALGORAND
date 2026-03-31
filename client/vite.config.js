import { defineConfig } from 'vite';

export default defineConfig({
  define: {
    'global': 'window',
    'process.env': {},
  },
  resolve: {
    alias: {
      'buffer': 'buffer',
    },
  },
});
