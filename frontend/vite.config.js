import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Adjust proxy target if your backend runs elsewhere.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: process.env.VITE_API_BASE || 'http://localhost:8000',
        changeOrigin: true
      },
      '/dl': {
        target: process.env.VITE_API_BASE || 'http://localhost:8000',
        changeOrigin: true
      }
    }
  }
});
