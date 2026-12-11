<script setup>
// 根布局：背景与 router-view。
import ScrollingBackdrop from './components/ScrollingBackdrop.vue'
</script>

<template>
  <ScrollingBackdrop :duration="90" />
  <div class="app-shell">
    <router-view />
  </div>
</template>
