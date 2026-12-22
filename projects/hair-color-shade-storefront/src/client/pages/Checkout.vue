<script setup lang="ts">
import { ref } from "vue";
import { findShade, money } from "../../shared/catalog";
import { price } from "../../shared/store";
import { useStore, type ServerView } from "../state";

const store = useStore();
const email = ref("");
const error = ref("");
const done = ref<{ order: string; total: number } | null>(null);
const busy = ref(false);
let key = "";

async function pay() {
  error.value = "";
  busy.value = true;
  // One key per checkout: a retry or double click returns the same order.
  key ||= `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  try {
    done.value = await store.post<ServerView & { order: string; total: number }>("/api/order", { key, email: email.value });
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <h1 tabindex="-1">Checkout</h1>
  <section v-if="done" class="card" role="status">
    <p><strong>Order {{ done.order }} placed.</strong> {{ money(done.total) }}, no money taken.</p>
    <p v-if="store.subscription"><RouterLink class="button" to="/subscription">Manage my subscription</RouterLink></p>
  </section>
  <section v-else-if="store.bag" class="card">
    <p>
      <strong>{{ findShade(store.bag.shadeId)?.name }}</strong>,
      {{ store.bag.weeks ? `every ${store.bag.weeks} weeks` : "one time" }}:
      {{ money(price(store.bag.shadeId, store.bag.weeks)) }}
    </p>
    <form novalidate @submit.prevent="pay">
      <label>Email <input v-model="email" type="email" autocomplete="email" required :aria-invalid="Boolean(error)" /></label>
      <p v-if="error" class="alert" role="alert">{{ error }}</p>
      <p><button :disabled="busy">Place test order</button></p>
    </form>
    <p class="muted">This demonstration never asks for card details.</p>
  </section>
  <p v-else>Your bag is empty. <RouterLink to="/">Find a shade</RouterLink>.</p>
</template>
