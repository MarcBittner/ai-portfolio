<script setup lang="ts">
import { onMounted, ref } from 'vue'
import JsBarcode from 'jsbarcode'

const props = defineProps<{ value: string }>()
const svg = ref<SVGSVGElement>()
onMounted(() => JsBarcode(svg.value!, props.value, { format: 'CODE128', width: 2, height: 60, fontSize: 14, margin: 12 }))
</script>

<template><svg ref="svg" class="barcode"></svg></template>
