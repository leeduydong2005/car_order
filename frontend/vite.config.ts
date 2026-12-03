import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: { assetsDir: 'web-assets' },
  server: { proxy: { '/api': 'http://127.0.0.1:8501', '/assets': 'http://127.0.0.1:8501', '/process': 'http://127.0.0.1:8501' } },
})
