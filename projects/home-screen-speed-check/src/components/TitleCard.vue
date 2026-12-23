<script setup>
import { inject, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({ title: Object, src: String, lazy: Boolean, tabbable: Boolean })
const el = ref(null)
const shown = ref(!props.lazy)
const watchTile = inject('watchTile')
let stop

onMounted(() => {
  if (!shown.value) stop = watchTile(el.value, () => (shown.value = true))
})
onBeforeUnmount(() => stop?.())
</script>

<template>
  <button ref="el" type="button" class="card" :tabindex="tabbable ? 0 : -1" :aria-label="`${title.name}, ${title.year}`">
    <img v-if="shown" :src="src" alt="" width="150" height="100" />
    <span v-else class="blank"></span>
    <span class="name">{{ title.name }}</span>
    <span v-if="title.progress" class="progress"><i :style="{ width: `${title.progress}%` }"></i></span>
  </button>
</template>
