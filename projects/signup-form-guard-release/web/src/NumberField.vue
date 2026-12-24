<script setup lang="ts">
import { computed, ref, watch } from "vue";
const props = withDefaults(defineProps<{ label: string; modelValue: number; max: number; step?: number; scale?: number; bare?: boolean }>(), { scale: 1 });
const emit = defineEmits<{ "update:modelValue": [number] }>();
const show = () => String(Number((props.modelValue * props.scale).toFixed(4)));
const text = ref(show());
const n = computed(() => Number(String(text.value).replace(",", ".")));
const bad = computed(() => String(text.value).trim() === "" || !Number.isFinite(n.value) || n.value < 0 || n.value > props.max);
watch(() => props.modelValue, () => { if (bad.value || Math.abs(n.value - props.modelValue * props.scale) > 1e-9) text.value = show(); });
// Only a number inside its range is passed on, so a half-typed one never changes the advice.
watch(text, () => { if (!bad.value && Math.abs(n.value / props.scale - props.modelValue) > 1e-12) emit("update:modelValue", n.value / props.scale); });
</script>
<template>
  <label :class="{ bare }"><span>{{ label }}</span>
    <input v-model="text" type="text" inputmode="decimal" :aria-label="label" :aria-invalid="bad">
    <small v-if="bad" class="red">0 to {{ max }}</small>
  </label>
</template>
