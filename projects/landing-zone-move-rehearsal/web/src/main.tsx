import { Component, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

/** Data the checks did not foresee must not leave a blank page. */
class Guard extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  render() {
    if (!this.state.broken) return this.props.children;
    return <main><h1>The loaded data could not be shown.</h1><p className="lead">Nothing was sent anywhere. Start again with the sample.</p><p className="lead"><button onClick={() => this.setState({ broken: false })}>Back to the sample data</button></p></main>;
  }
}

createRoot(document.getElementById("root")!).render(<Guard><App /></Guard>);
