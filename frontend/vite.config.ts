import path from 'path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

export default defineConfig({
  plugins: [react()],
  cacheDir: '.vite-cache',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src-market'),
    },
  },
  server: {
    port: 3000,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) {
            return;
          }

          if (
            id.includes('@react-three/fiber') ||
            id.includes('@react-three/drei') ||
            id.includes('three')
          ) {
            return 'three-stack';
          }

          if (id.includes('@supabase')) {
            return 'supabase-stack';
          }

          if (id.includes('framer-motion')) {
            return 'motion-stack';
          }

          if (id.includes('react') || id.includes('scheduler')) {
            return 'react-stack';
          }
        },
      },
    },
  },
});
