import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { defineConfig } = require("../frontend/node_modules/vitest/dist/config.js");
const react = require("../frontend/node_modules/@vitejs/plugin-react/dist/index.js").default;

const rootDir = path.resolve(__dirname, "..");
const frontendDir = path.resolve(rootDir, "frontend");
const nm = path.resolve(frontendDir, "node_modules");

export default defineConfig({
  root: frontendDir,
  plugins: [react()],
  server: {
    fs: {
      allow: [rootDir],
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: [path.resolve(__dirname, "vitest.setup.ts")],
    include: ["../tests/*.test.{ts,tsx}"],
  },
  resolve: {
    alias: {
      "@": frontendDir,
      "vitest": path.resolve(nm, "vitest"),
      "next/navigation": path.resolve(nm, "next/navigation.js"),
      "next/link": path.resolve(nm, "next/link.js"),
      "react/jsx-dev-runtime": path.resolve(nm, "react/jsx-dev-runtime.js"),
      "react/jsx-runtime": path.resolve(nm, "react/jsx-runtime.js"),
      "react": path.resolve(nm, "react"),
      "react-dom": path.resolve(nm, "react-dom"),
      "@testing-library/react": path.resolve(nm, "@testing-library/react"),
      "@testing-library/jest-dom/vitest": path.resolve(nm, "@testing-library/jest-dom/vitest.js"),
    },
  },
});
