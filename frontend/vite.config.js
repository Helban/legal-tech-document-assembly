import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The React dev server proxies /api to the FastAPI backend so the front-end
// calls same-origin paths in development, matching how it is deployed behind
// one domain in production.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
