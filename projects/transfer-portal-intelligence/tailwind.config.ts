import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#f6f7f9", card: "#ffffff", ink: "#1b2430", muted: "#5d6b7c", line: "#dde2e9",
        brand: "#1f5fbf", good: "#13795b", warn: "#a15c00", bad: "#b3261e", navy: "#0f2747",
      },
      screens: { md: "721px" },
      maxWidth: { page: "1180px" },
      fontFamily: { sans: ['system-ui', '-apple-system', '"Segoe UI"', "Roboto", "sans-serif"] },
    },
  },
  plugins: [],
};
export default config;
