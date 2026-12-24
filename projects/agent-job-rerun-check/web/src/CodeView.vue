<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import type { Severity } from "./types";

const props = defineProps<{ code: string; marks: Map<number, Severity>; at: number }>();
defineEmits<{ edit: [] }>();
const lines = computed(() => props.code.replace(/\n$/, "").split("\n"));
const box = ref<HTMLElement>();

watch(() => [props.at, props.code], async () => {
  await nextTick();
  const line = box.value?.querySelector<HTMLElement>(".at");
  if (line && box.value) box.value.scrollTop = line.offsetTop - box.value.clientHeight / 2;
}, { immediate: true });
</script>

<template>
  <section class="code">
    <div class="row head">
      <h3>The code</h3>
      <button @click="$emit('edit')">Change the code</button>
    </div>
    <div ref="box" class="lines" tabindex="0" aria-label="Code with marked lines">
      <div v-for="(l, i) in lines" :key="i" :class="[marks.get(i + 1), { at: i + 1 === at }]"><i>{{ i + 1 }}</i><span>{{ l || " " }}</span></div>
    </div>
  </section>
</template>
