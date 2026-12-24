import { Component, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { forget } from "./store";
import "./style.css";

/** The files are kept in the tab, so without this a file that breaks the page would break every reload too. */
class Fallback extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() {
    return { broken: true };
  }
  render() {
    if (!this.state.broken) return this.props.children;
    return (
      <main>
        <h1>The review stopped on something it cannot read</h1>
        <p>Your files were not sent anywhere. Start again with the sample, then open your files one at a time.</p>
        <button
          type="button"
          onClick={() => {
            forget();
            location.reload();
          }}
        >
          Start again with the sample
        </button>
      </main>
    );
  }
}

createRoot(document.getElementById("root")!).render(
  <Fallback>
    <App />
  </Fallback>,
);
