<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import Hls from 'hls.js'

const props = defineProps({
  playUrl: { type: String, default: '' },
})

const videoRef = ref(null)
let hls = null

function destroy() {
  if (hls) {
    hls.destroy()
    hls = null
  }
}

function load(url) {
  const video = videoRef.value
  if (!video || !url) return
  destroy()
  if (Hls.isSupported()) {
    hls = new Hls()
    hls.loadSource(url)
    hls.attachMedia(video)
  } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
    video.src = url
  }
}

watch(
  () => props.playUrl,
  (url) => load(url),
  { immediate: true },
)

onBeforeUnmount(destroy)
</script>

<template>
  <div class="player-shell">
    <video ref="videoRef" controls playsinline />
  </div>
</template>
