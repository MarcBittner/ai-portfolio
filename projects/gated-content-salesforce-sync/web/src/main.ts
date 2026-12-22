import { createPinia } from 'pinia'
import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import './style.css'
import CmsView from './views/CmsView.vue'
import DeskView from './views/DeskView.vue'
import LibraryView from './views/LibraryView.vue'

const router = createRouter({
  history: createWebHistory('/'),
  routes: [
    { path: '/', component: DeskView },
    { path: '/library', component: LibraryView },
    { path: '/cms', component: CmsView },
  ],
})

createApp(App).use(createPinia()).use(router).mount('#app')
