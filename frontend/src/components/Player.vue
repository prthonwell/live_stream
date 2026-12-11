<script setup>
// HLS 播放器（hls.js）。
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
  const video = videoRef.value
  if (video) {
    video.removeAttribute('src')
    video.load()
  }
}

function load(url) {
  const video = videoRef.value
  if (!video || !url) return
  destroy()
  if (Hls.isSupported()) {
    // Align closer to live edge: MediaMTX uses ~1s segments; stay ~2 segments behind.
    hls = new Hls({
      lowLatencyMode: false,
      liveSyncDurationCount: 2,
      liveMaxLatencyDurationCount: 4,
      maxLiveSyncPlaybackRate: 1.1,
    })
    hls.loadSource(url)
    hls.attachMedia(video)
    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      video.play().catch(() => {})
    })
  } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
    video.src = url
    video.play().catch(() => {})
  }
}

function reload() {
  if (props.playUrl) load(props.playUrl)
}

watch(
  () => props.playUrl,
  (url) => load(url),
  { immediate: true },
)

onBeforeUnmount(destroy)

defineExpose({ reload })
</script>

<template>
  <div class="player-shell">
    <video ref="videoRef" controls playsinline />
  </div>
</template>
