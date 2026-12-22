<script setup lang="ts">
import { money, type Shade } from "../../shared/catalog";
defineProps<{ shade: Shade; why?: string }>();
</script>

<template>
  <li class="card">
    <span class="swatch" :style="{ background: shade.hex }" aria-hidden="true"></span>
    <RouterLink :to="`/shades/${shade.id}`">{{ shade.name }}</RouterLink>
    <div class="muted">Level {{ shade.level }} · {{ money(shade.cents) }}</div>
    <div v-if="why" class="muted">{{ why }}</div>
  </li>
</template>
