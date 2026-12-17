import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
const apiTarget = process.env.API_TARGET || "http://127.0.0.1:3000"

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy: { "/api": apiTarget } },
  preview: { port: 5173, strictPort: true, proxy: { "/api": apiTarget } },
})
