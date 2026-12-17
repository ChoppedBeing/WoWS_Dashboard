import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// base './' : FastAPI が dist をどのパスで配信してもアセットが解決できるように相対パスにする
export default defineConfig({
  base: './',
  plugins: [svelte()],
  build: { emptyOutDir: true },
  server: {
    // 開発時のみ: バックエンド (uvicorn 既定ポート想定) へプロキシ
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
});
