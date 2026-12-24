import { CssBaseline, createTheme, ThemeProvider } from "@mui/material";
import { createRoot } from "react-dom/client";
import App from "./App";

const theme = createTheme({ palette: { primary: { main: "#7a2e0e" }, success: { main: "#1b5e20" }, warning: { main: "#8a4b00" }, error: { main: "#a31515" }, text: { secondary: "#4a4a4a" } } });

createRoot(document.getElementById("root")!).render(
  <ThemeProvider theme={theme}><CssBaseline /><App /></ThemeProvider>,
);
