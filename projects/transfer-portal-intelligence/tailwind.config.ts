import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#eef1ee", card: "#ffffff", ink: "#15221c", muted: "#57665e", line: "#d9e0db", soft: "#f6f8f6",
        pine: "#0f5b3e", deep: "#0b2a20", moss: "#dcebe3", flag: "#f5c02e", flagsoft: "#fdf3d3",
        accent: "rgb(var(--accent) / <alpha-value>)", accentsoft: "rgb(var(--accentsoft) / <alpha-value>)",
        school: "#0f5b3e", player: "#b4501a", calc: "#2f5fa8", unknown: "#8b978f",
        sample: "#6a4bb0", samplesoft: "#efeafa", bad: "#a62b23", badsoft: "#fbe9e7", warn: "#8a5a00",
        brand: "#0f5b3e", good: "#0f5b3e", navy: "#0b2a20",
      },
      screens: { md: "760px", lg: "1080px" },
      maxWidth: { page: "1240px" },
      fontFamily: { sans: ['"Hanken Grotesk Variable"', "system-ui", "sans-serif"], display: ['"Archivo Variable"', "system-ui", "sans-serif"] },
      boxShadow: { card: "0 1px 2px rgb(11 42 32 / .05)", pop: "0 12px 40px rgb(11 42 32 / .22)" },
    },
  },
  plugins: [],
};
export default config;
