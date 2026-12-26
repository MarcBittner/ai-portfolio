import { Component, StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

class Guard extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() {
    return { broken: true };
  }
  render() {
    if (!this.state.broken) return this.props.children;
    const again = () => {
      try { localStorage.clear(); } catch { /* nothing stored, nothing to clear */ }
      location.assign("/");
    };
    return <main><h1>The desk ran into an error</h1><p>Your changes could not be shown. Start again from the sample.</p><button className="primary" onClick={again}>Reset sample data</button></main>;
  }
}

createRoot(document.getElementById("root")!).render(<StrictMode><Guard><App /></Guard></StrictMode>);
