<script setup lang="ts">
import { useStore } from "./state";
const store = useStore();
</script>

<template>
  <a class="skip" href="#main">Skip to content</a>
  <header>
    <nav aria-label="Main">
      <strong>Shade store</strong>
      <RouterLink to="/">Find my shade</RouterLink>
      <RouterLink to="/checkout">Bag ({{ store.bag ? 1 : 0 }})</RouterLink>
      <RouterLink to="/subscription">My subscription</RouterLink>
      <RouterLink to="/salon">Salon visit</RouterLink>
      <RouterLink to="/quality">Site checks</RouterLink>
    </nav>
  </header>
  <main id="main"><RouterView /></main>
  <footer>A demonstration store. The shades, prices and salons are invented. No payment is taken and nothing ships.</footer>
</template>
