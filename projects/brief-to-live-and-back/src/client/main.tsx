import { createRoot } from "react-dom/client";
import "@fontsource/instrument-serif/latin-400.css";
import "@fontsource-variable/instrument-sans/wght.css";
import "./desk.css";
import { App } from "./App";

createRoot(document.getElementById("root")!).render(<App />);
