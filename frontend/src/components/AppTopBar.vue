<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { logout as apiLogout, updateMe } from '../api/auth'

defineProps({
  showSearch: { type: Boolean, default: false },
  search: { type: String, default: '' },
})
const emit = defineEmits(['update:search'])

const user = useUserStore()
const router = useRouter()
const route = useRoute()
const showBack = computed(() => route.name === 'stream-play' || route.name === 'users')

const showProfile = ref(false)
const saving = ref(false)
const profileError = ref('')
const profileForm = ref({
  displayName: '',
  password: '',
})

function openProfile() {
  profileForm.value = {
    displayName: user.user?.displayName || '',
    password: '',
  }
  profileError.value = ''
  showProfile.value = true
}

async function saveProfile() {
  saving.value = true
  profileError.value = ''
  try {
    const payload = {
      displayName: profileForm.value.displayName,
    }
    if (profileForm.value.password) {
      payload.password = profileForm.value.password
    }
    const res = await updateMe(payload)
    user.setSession(user.accessToken, res.data)
    showProfile.value = false
  } catch (e) {
    profileError.value = e.message || '保存失败'
  } finally {
    saving.value = false
  }
}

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
      <button class="btn btn-ghost" type="button" @click="openProfile">编辑资料</button>
      <button class="btn" type="button" @click="onLogout">退出</button>
    </div>
  </header>

  <div v-if="showProfile" class="dialog-mask" @click.self="showProfile = false">
    <div class="dialog">
      <h2 class="page-title" style="margin-bottom: 12px; font-size: 22px">编辑资料</h2>
      <form @submit.prevent="saveProfile">
        <div class="form-row">
          <label>用户名</label>
          <input class="input" :value="user.user?.username" disabled />
        </div>
        <div class="form-row">
          <label>显示名</label>
          <input v-model="profileForm.displayName" class="input" maxlength="64" />
        </div>
        <div class="form-row">
          <label>新密码（不改请留空）</label>
          <input
            v-model="profileForm.password"
            class="input"
            type="password"
            autocomplete="new-password"
          />
        </div>
        <p v-if="profileError" class="error">{{ profileError }}</p>
        <div style="display: flex; gap: 8px; justify-content: flex-end; margin-top: 8px">
          <button class="btn btn-ghost" type="button" @click="showProfile = false">取消</button>
          <button class="btn btn-primary" type="submit" :disabled="saving">
            {{ saving ? '保存中…' : '保存' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
