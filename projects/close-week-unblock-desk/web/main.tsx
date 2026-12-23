import { createRoot } from "react-dom/client";
import { Provider } from "react-redux";
import { App } from "./App";
import { load, store } from "./store";

store.dispatch(load());
createRoot(document.getElementById("root")!).render(
  <Provider store={store}>
    <App />
  </Provider>,
);
