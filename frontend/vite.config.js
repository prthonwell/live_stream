import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/live': {
        // Direct to MediaMTX HLS (serve_local :8080 is optional for packaged runs)
        target: 'http://127.0.0.1:8888',
        changeOrigin: true,
      },
    },
  },
})
