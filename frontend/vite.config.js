import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the browser talks to Vite (same origin) and Vite forwards /api to the backend,
// so no CORS setup is needed. Change VITE_API_TARGET if your backend is not on port 8000.
const target = process.env.VITE_API_TARGET || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": { target, changeOrigin: true } } },
});
