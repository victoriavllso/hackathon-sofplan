import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// O front chama sempre /api no mesmo domínio. Em produção (Vercel) o roteamento
// manda /api para o FastAPI; no desenvolvimento, o Vite faz proxy para o uvicorn.
// O backend não tem CORS de propósito.
const alvoApi = process.env.API_ALVO ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target: alvoApi, changeOrigin: false },
    },
  },
  preview: {
    proxy: {
      '/api': { target: alvoApi, changeOrigin: false },
    },
  },
})
