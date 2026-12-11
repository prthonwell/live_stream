<script setup>
// 登录页。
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
  <div class="login-screen">
    <div class="login-panel glass-panel">
      <h1 class="page-title">登录</h1>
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
  </div>
</template>

<style scoped>
.login-screen {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 16px;
}

.login-panel {
  width: 100%;
  max-width: 420px;
  padding: 28px 24px;
}

.login-panel h1 {
  margin: 0 0 24px;
  font-size: 32px;
}
</style>
