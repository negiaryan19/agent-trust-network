import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${process.env.PORT || "8000"}`,
        // Preserve the browser's Host/Origin pair for the local operator check.
        changeOrigin: false,
      },
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    rollupOptions: {
      output: {
        manualChunks: {
          "vendor-flow": ["@xyflow/react"],
          "vendor-charts": ["recharts"],
          "vendor-motion": ["motion", "lucide-react"],
        },
      },
    },
  },
});
