<script setup>
import ScrollingBackdrop from './components/ScrollingBackdrop.vue'
</script>

<template>
  <ScrollingBackdrop :duration="90" />
  <div class="app-shell">
    <router-view />
  </div>
</template>
