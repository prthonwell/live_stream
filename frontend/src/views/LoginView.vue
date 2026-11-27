<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { login } from '../api/auth'
import { useUserStore } from '../stores/user'

const username = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)
const router = useRouter()
const route = useRoute()
const user = useUserStore()

async function onSubmit() {
  error.value = ''
  loading.value = true
  try {
    const res = await login(username.value.trim(), password.value)
    user.setSession(res.data.accessToken, res.data.user)
    router.replace(route.query.redirect || '/streams')
  } catch (e) {
    error.value = e.message || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="page" style="max-width: 420px; padding-top: 64px">
    <h1 style="margin-bottom: 8px">登录</h1>
    <p class="muted" style="margin-bottom: 24px">账号密码登录 · Token 有效 4 小时</p>
    <form @submit.prevent="onSubmit">
      <div class="form-row">
        <label>用户名</label>
        <input v-model="username" class="input" autocomplete="username" required />
      </div>
      <div class="form-row">
        <label>密码</label>
        <input v-model="password" class="input" type="password" autocomplete="current-password" required />
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <button class="btn btn-primary" style="width: 100%" type="submit" :disabled="loading">
        {{ loading ? '登录中…' : '登录' }}
      </button>
    </form>
  </div>
</template>
