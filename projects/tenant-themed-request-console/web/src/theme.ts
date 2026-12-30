import { createTheme, type Theme } from "@mui/material/styles";
import type { ThemeTokens } from "./api";

export const MIN_CONTRAST = 4.5;

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** Every pair of colours a brand puts text on; a brand that fails one is not applied. */
export function themeChecks(t: ThemeTokens) {
  return [
    { label: "White text on the main colour", ratio: contrast("#ffffff", t.primary) },
    { label: "Main colour as text on the page", ratio: contrast(t.primary, t.background) },
    { label: "White text on the second colour", ratio: contrast("#ffffff", t.secondary) },
  ].map((c) => ({ ...c, ok: c.ratio >= MIN_CONTRAST }));
}

export function buildTheme(t: ThemeTokens): Theme {
  const compact = t.density === "compact";
  return createTheme({
    palette: {
      primary: { main: t.primary, contrastText: "#ffffff" },
      secondary: { main: t.secondary, contrastText: "#ffffff" },
      background: { default: t.background, paper: "#ffffff" },
    },
    shape: { borderRadius: t.radius },
    spacing: compact ? 6 : 8,
    typography: {
      fontFamily: t.font === "serif" ? "Georgia, 'Times New Roman', serif" : "system-ui, sans-serif",
      h1: { fontSize: "1.5rem", fontWeight: 700 },
      h2: { fontSize: "1.15rem", fontWeight: 700 },
    },
    components: {
      MuiTextField: { defaultProps: { size: compact ? "small" : "medium", fullWidth: true } },
      MuiButton: { defaultProps: { variant: "contained", disableElevation: true },
                   styleOverrides: { root: { minHeight: 44, textTransform: "none" } } },
      MuiCard: { defaultProps: { variant: "outlined" } },
      MuiButtonBase: {
        styleOverrides: { root: { "&.Mui-focusVisible": { outline: "3px solid #111", outlineOffset: 2 } } },
      },
    },
  });
}
