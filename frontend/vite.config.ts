import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Em desenvolvimento (vite dev) esta configuração faz proxy de /api para o backend.
// Em produção o proxy é feito pelo nginx.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 3000,
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET || 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})