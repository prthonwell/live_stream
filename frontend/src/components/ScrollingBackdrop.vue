<script setup>
// 全屏滚动背景装饰组件。
defineProps({
  /** full loop duration in seconds; larger = slower */
  duration: { type: Number, default: 80 },
})
</script>

<template>
  <div class="backdrop" aria-hidden="true">
    <div class="backdrop-track" :style="{ animationDuration: `${duration}s` }">
      <img class="backdrop-strip" src="/bg/strip.jpg" alt="" draggable="false" />
      <img class="backdrop-strip" src="/bg/strip.jpg" alt="" draggable="false" />
    </div>
    <div class="backdrop-veil" />
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background: #000;
}

.backdrop-track {
  display: flex;
  height: 100%;
  width: max-content;
  will-change: transform;
  animation-name: backdrop-scroll;
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}

.backdrop-strip {
  display: block;
  height: 100%;
  width: auto;
  min-width: 100vw;
  flex-shrink: 0;
  object-fit: cover;
  object-position: center center;
  user-select: none;
}

.backdrop-veil {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, rgba(0, 0, 0, 0.55) 0%, rgba(0, 0, 0, 0.35) 35%, rgba(0, 0, 0, 0.5) 100%),
    rgba(0, 0, 0, 0.28);
}

@keyframes backdrop-scroll {
  from {
    transform: translate3d(0, 0, 0);
  }
  to {
    transform: translate3d(-50%, 0, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .backdrop-track {
    animation: none;
  }
}
</style>
