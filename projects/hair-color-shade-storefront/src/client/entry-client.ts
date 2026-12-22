import { createStoreApp } from "./app";
import { watchVitals } from "./vitals";
import "./tokens.css";

declare global {
  interface Window {
    __STATE__?: Record<string, never>;
  }
}

const { app, pinia, router } = createStoreApp(false);
if (window.__STATE__) pinia.state.value = window.__STATE__;
router.afterEach((to, from) => {
  if (!from.matched.length) return;
  document.title = `${String(to.meta.title)} | Shade store`;
  setTimeout(() => document.querySelector<HTMLElement>("h1")?.focus(), 50);
});
router.isReady().then(() => {
  app.mount("#app");
  // After hydration: a metric that lands earlier would not match the server HTML.
  watchVitals();
  document.documentElement.dataset.ready = "1";
});
