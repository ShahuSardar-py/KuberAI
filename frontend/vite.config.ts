import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// VITE_API_TARGET: where the KuberAI backend lives.
// Host dev -> http://localhost:8000 ; in Docker -> http://backend:8000
const target = process.env.VITE_API_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 3000,
    proxy: {
      "/api": { target, changeOrigin: true },
      "/health": { target, changeOrigin: true },
    },
  },
});
