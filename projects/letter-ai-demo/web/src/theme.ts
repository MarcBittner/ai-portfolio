import { createTheme, type PaletteMode } from "@mui/material/styles";

export function makeTheme(mode: PaletteMode) {
  const dark = mode === "dark";
  return createTheme({
    palette: {
      mode,
      primary: { main: dark ? "#8fa8ff" : "#2447c5" },
      secondary: { main: dark ? "#6fd3c0" : "#0b7a6b" },
      success: { main: dark ? "#5fd08a" : "#18794e" },
      warning: { main: dark ? "#f0b15a" : "#9a5b00" },
      error: { main: dark ? "#ff8a8a" : "#b3261e" },
      background: { default: dark ? "#0f1420" : "#f5f6fa", paper: dark ? "#171e2e" : "#ffffff" },
      divider: dark ? "rgba(255,255,255,0.10)" : "rgba(20,30,60,0.12)",
    },
    shape: { borderRadius: 12 },
    typography: {
      fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
      h3: { fontWeight: 750, letterSpacing: "-0.02em", lineHeight: 1.15 },
      h4: { fontWeight: 750, letterSpacing: "-0.015em" },
      h5: { fontWeight: 700, letterSpacing: "-0.01em" },
      h6: { fontWeight: 700 },
      button: { textTransform: "none", fontWeight: 650 },
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          "@media (prefers-reduced-motion: reduce)": { "*, *::before, *::after": { animationDuration: "0.01ms !important", transitionDuration: "0.01ms !important", scrollBehavior: "auto !important" } },
          ":focus-visible": { outline: `3px solid ${dark ? "#8fa8ff" : "#2447c5"}`, outlineOffset: 2 },
        },
      },
      MuiTypography: { defaultProps: { variantMapping: { subtitle1: "p", subtitle2: "p" } } },
      MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { backgroundImage: "none" } } },
      MuiCard: { defaultProps: { variant: "outlined" } },
      MuiButton: { defaultProps: { disableElevation: true } },
      MuiChip: { styleOverrides: { root: { fontWeight: 600 } } },
      MuiTableCell: { styleOverrides: { head: { fontWeight: 700, whiteSpace: "nowrap" } } },
    },
  });
}
