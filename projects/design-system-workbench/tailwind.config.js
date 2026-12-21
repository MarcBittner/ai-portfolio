export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        surface: "var(--ds-surface)", ink: "var(--ds-ink)", muted: "var(--ds-muted)",
        brand: "var(--ds-brand)", "brand-ink": "var(--ds-brand-ink)", line: "var(--ds-line)",
        danger: "var(--ds-danger)",
      },
      borderRadius: { ds: "var(--ds-radius)" },
    },
  },
};
