import { Component, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

/** A file this reader did not foresee must not leave an empty page. */
class Guard extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render() {
    return this.state.failed ? <main><h1>These files could not be compared</h1>
      <p>Something in them is not in a form this page can read. Nothing was sent.</p>
      <button className="primary" onClick={() => location.reload()}>Start again with the sample</button></main> : this.props.children;
  }
}

createRoot(document.getElementById("root")!).render(<Guard><App /></Guard>);
