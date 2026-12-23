<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { GAP, TILE, visibleRange } from '../lib/window.js'
import TitleCard from './TitleCard.vue'

const props = defineProps({ row: Object, index: Number, focus: Object, options: Object, art: Function })
const emit = defineEmits(['pick'])
const strip = ref(null)
const scrollLeft = ref(0)
const width = ref(0)

const range = computed(() =>
  props.options.window ? visibleRange(scrollLeft.value, width.value, props.row.titles.length) : [0, props.row.titles.length],
)
const shown = computed(() => props.row.titles.slice(...range.value).map((t, i) => ({ title: t, col: range.value[0] + i })))

onMounted(() => (width.value = strip.value.clientWidth))

watch(
  () => props.focus,
  async ({ row, col }) => {
    if (row !== props.index) return
    const el = strip.value
    const left = col * (TILE + GAP)
    if (left < el.scrollLeft) el.scrollLeft = left
    else if (left + TILE > el.scrollLeft + el.clientWidth) el.scrollLeft = left + TILE - el.clientWidth
    scrollLeft.value = el.scrollLeft
    await nextTick()
    el.querySelector(`[data-col="${col}"] button`)?.focus({ preventScroll: true })
    el.closest('.row').scrollIntoView({ block: 'nearest' })
  },
)
</script>

<template>
  <section class="row">
    <h3>{{ row.name }}</h3>
    <div ref="strip" class="strip" @scroll.passive="scrollLeft = strip.scrollLeft">
      <div class="track" :style="{ width: `${row.titles.length * (TILE + GAP)}px` }">
        <div v-for="s in shown" :key="s.title.id" class="slot" :data-col="s.col" :style="{ left: `${s.col * (TILE + GAP)}px` }">
          <TitleCard
            :title="s.title"
            :src="art(s.title.id)"
            :lazy="options.lazy"
            :tabbable="index === focus.row && s.col === focus.col"
            @click="emit('pick', { row: index, col: s.col })"
          />
        </div>
      </div>
    </div>
  </section>
</template>
