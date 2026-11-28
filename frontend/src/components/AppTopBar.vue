<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { logout as apiLogout } from '../api/auth'

defineProps({
  showSearch: { type: Boolean, default: false },
  search: { type: String, default: '' },
})
const emit = defineEmits(['update:search'])

const user = useUserStore()
const router = useRouter()
const route = useRoute()
const showBack = computed(() => route.name === 'stream-play' || route.name === 'users')

async function onLogout() {
  try {
    await apiLogout()
  } catch (_) {
    /* ignore */
  }
  user.clear()
  router.push('/login')
}
</script>

<template>
  <header class="topbar">
    <router-link class="brand" to="/streams">LIVE</router-link>
    <router-link v-if="showBack" class="btn btn-ghost" to="/streams">返回</router-link>
    <input
      v-if="showSearch"
      class="input topbar-search"
      type="search"
      placeholder="搜索视频流名称或创建者"
      :value="search"
      @input="emit('update:search', $event.target.value)"
    />
    <div class="topbar-actions">
      <router-link v-if="user.isAdmin" class="btn btn-ghost" to="/users">用户管理</router-link>
      <span class="muted">{{ user.user?.displayName || user.user?.username }}</span>
      <button class="btn" type="button" @click="onLogout">退出</button>
    </div>
  </header>
</template>
