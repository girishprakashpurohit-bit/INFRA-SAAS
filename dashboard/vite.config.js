import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Proxy /api calls to monitoring service (Member 2)
      '/api/metrics':  { target: 'http://host.docker.internal:8002', changeOrigin: true },
      '/api/tokens':   { target: 'http://host.docker.internal:8002', changeOrigin: true },
      // Proxy /api/analyze to agent service (Member 1)
      '/api/analyze':  { target: 'http://host.docker.internal:8001', changeOrigin: true },
      '/api/iac':      { target: 'http://host.docker.internal:8001', changeOrigin: true },
    },
  },
})
