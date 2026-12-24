import { createApp } from "vue";
import Desk from "./Desk.vue";
import Payee from "./Payee.vue";
import "./style.css";

const token = location.pathname.match(/^\/payee\/([\w-]+)$/)?.[1];
(token ? createApp(Payee, { token }) : createApp(Desk)).mount("#app");
