import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, path.resolve(__dirname, '..'), 'BACKEND_');
  const target = `http://${env.BACKEND_HOST || '127.0.0.1'}:${env.BACKEND_PORT || '8000'}`;
  const proxy = { '/api': { target, changeOrigin: true } };
  return {
    plugins: [react()],
    resolve: { alias: { '@shared': path.resolve(__dirname, 'shared') } },
    server: { port: 5173, strictPort: true, proxy },
    preview: { proxy },
  };
});
