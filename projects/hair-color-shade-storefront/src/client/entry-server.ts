import { renderToString } from "vue/server-renderer";
import { createStoreApp } from "./app";
import { useStore, type ServerView } from "./state";

export async function render(url: string, view: ServerView) {
  const { app, pinia, router } = createStoreApp(true);
  useStore(pinia).apply(view);
  await router.push(url);
  await router.isReady();
  const html = await renderToString(app);
  const notFound = router.currentRoute.value.matched[0]?.path === "/:rest(.*)*";
  return { html, state: pinia.state.value, title: `${String(router.currentRoute.value.meta.title)} | Shade store`, status: notFound ? 404 : 200 };
}
