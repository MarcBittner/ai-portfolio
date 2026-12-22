import { createPinia } from "pinia";
import { createSSRApp } from "vue";
import { createMemoryHistory, createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import Finder from "./pages/Finder.vue";
import NotFound from "./pages/NotFound.vue";

export const routes = [
  { path: "/", component: Finder, meta: { title: "Find your hair color shade" } },
  { path: "/shades/:id", component: () => import("./pages/Shade.vue"), meta: { title: "Shade" } },
  { path: "/checkout", component: () => import("./pages/Checkout.vue"), meta: { title: "Checkout" } },
  { path: "/subscription", component: () => import("./pages/Subscription.vue"), meta: { title: "My subscription" } },
  { path: "/salon", component: () => import("./pages/Salon.vue"), meta: { title: "Book a salon visit" } },
  { path: "/quality", component: () => import("./pages/Quality.vue"), meta: { title: "Speed and guide checks" } },
  { path: "/:rest(.*)*", component: NotFound, meta: { title: "Page not found" } },
];

export function createStoreApp(server: boolean) {
  const app = createSSRApp(App);
  const pinia = createPinia();
  const router = createRouter({
    history: server ? createMemoryHistory() : createWebHistory(),
    routes,
    scrollBehavior: () => ({ top: 0 }),
  });
  app.use(pinia).use(router);
  return { app, pinia, router };
}
