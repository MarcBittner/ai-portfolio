<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import type { IScannerControls } from '@zxing/browser'

const emit = defineEmits<{ scan: [code: string]; close: [] }>()
const video = ref<HTMLVideoElement>()
const error = ref('')
let controls: IScannerControls | undefined
let closed = false

onMounted(async () => {
  try {
    // ZXing decodes in JavaScript, so iOS Safari works without the BarcodeDetector API.
    const [{ BrowserMultiFormatReader }, { BarcodeFormat, DecodeHintType }] = await Promise.all([import('@zxing/browser'), import('@zxing/library')])
    const reader = new BrowserMultiFormatReader(new Map([[DecodeHintType.POSSIBLE_FORMATS, [BarcodeFormat.CODE_128]]]))
    const seen = new Set<string>()
    const started = await reader.decodeFromConstraints(
      { video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } } },
      video.value!,
      (result) => {
        const code = result?.getText()
        if (code && !seen.has(code)) {
          seen.add(code)
          navigator.vibrate?.(60)
          emit('scan', code)
        }
      },
    )
    if (closed) started.stop()
    else controls = started
  } catch (e) {
    error.value = (e as Error).name === 'NotAllowedError' ? 'Camera permission was refused. Type the barcode instead.' : 'No usable camera. Type the barcode instead.'
  }
})

onBeforeUnmount(() => {
  closed = true
  controls?.stop()
})
</script>

<template>
  <div class="camera">
    <p v-if="error" class="alert">{{ error }}</p>
    <video v-else ref="video" muted playsinline autoplay></video>
    <button type="button" @click="emit('close')">Close camera</button>
  </div>
</template>
