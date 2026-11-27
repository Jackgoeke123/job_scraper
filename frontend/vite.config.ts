import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Backend port follows PORT=... passed through by run.sh dev.
const apiPort = process.env.VITE_API_PORT ?? '8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Dev server talks to the FastAPI backend without CORS friction.
    proxy: { '/api': `http://127.0.0.1:${apiPort}` },
  },
})
