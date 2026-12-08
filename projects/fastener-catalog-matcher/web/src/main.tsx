import { CssBaseline, ThemeProvider, createTheme } from "@mui/material";
import { createRoot } from "react-dom/client";
import App from "./App";

const theme = createTheme({
  palette: { mode: "light", primary: { main: "#1f4e79" }, secondary: { main: "#b4540a" } },
  typography: { fontSize: 13 },
  components: { MuiTableCell: { styleOverrides: { root: { padding: "6px 10px" } } } },
});

createRoot(document.getElementById("root")!).render(
  <ThemeProvider theme={theme}><CssBaseline /><App /></ThemeProvider>,
);
