<script setup lang="ts">
defineProps<{ v: string }>();
</script>
<template><span :class="['tag', v]">{{ v.replace("_", " ") }}</span></template>
