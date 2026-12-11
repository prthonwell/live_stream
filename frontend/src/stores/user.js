// Pinia 用户会话：token、角色与 canPublish。
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

const TOKEN_KEY = 'ls_access_token'
const USER_KEY = 'ls_user'

export const useUserStore = defineStore('user', () => {
  const accessToken = ref(sessionStorage.getItem(TOKEN_KEY) || '')
  const user = ref(JSON.parse(sessionStorage.getItem(USER_KEY) || 'null'))

  const isAdmin = computed(() => user.value?.role === 'admin')
  const canPublish = computed(
    () => user.value?.role === 'admin' || !!user.value?.canPublish,
  )
  const isLoggedIn = computed(() => !!accessToken.value)

  function setSession(token, profile) {
    accessToken.value = token
    user.value = profile
    sessionStorage.setItem(TOKEN_KEY, token)
    sessionStorage.setItem(USER_KEY, JSON.stringify(profile))
  }

  function clear() {
    accessToken.value = ''
    user.value = null
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(USER_KEY)
  }

  return { accessToken, user, isAdmin, canPublish, isLoggedIn, setSession, clear }
})
