import { createTheme } from "@mui/material/styles";

export const theme = createTheme({
  palette: {
    mode: "light",
    primary: { main: "#1d3557" },
    secondary: { main: "#457b9d" },
    background: { default: "#f4f6f9", paper: "#ffffff" },
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
    h1: { fontSize: "1.45rem", fontWeight: 700 },
    h2: { fontSize: "1.1rem", fontWeight: 650 },
    h3: { fontSize: "0.98rem", fontWeight: 650 },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiCard: { defaultProps: { variant: "outlined" } },
    MuiButton: { defaultProps: { disableElevation: true } },
  },
});
