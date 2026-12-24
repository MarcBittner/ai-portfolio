import { Component, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

/** A state this page did not foresee must not leave an empty page. */
class Guard extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render() {
    return this.state.failed ? <main><h1>The page met something it cannot show</h1>
      <p>Something in the saved box is not in the form it expects. The button removes it and loads a new sample box.</p>
      <button className="primary" onClick={() => { try { localStorage.clear(); sessionStorage.clear(); } catch { /* storage is off, a reload is enough */ } location.reload(); }}>Start again with the sample box</button></main> : this.props.children;
  }
}

createRoot(document.getElementById("root")!).render(<Guard><App /></Guard>);
