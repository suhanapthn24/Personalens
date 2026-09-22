import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        mastery: "#2563eb",
        confidence: "#059669",
        uncertainty: "#d97706",
        danger: "#dc2626",
      },
    },
  },
  plugins: [],
};
export default config;
