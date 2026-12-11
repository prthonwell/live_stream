<script setup>
// 顶栏导航、资料编辑与登出。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { logout as apiLogout, updateMe } from '../api/auth'

const MAX_AVATAR_BYTES = 1 * 1024 * 1024

defineProps({
  showSearch: { type: Boolean, default: false },
  search: { type: String, default: '' },
})
const emit = defineEmits(['update:search'])

const user = useUserStore()
const router = useRouter()
const route = useRoute()
const showBack = computed(() => route.name === 'stream-play')

const showProfile = ref(false)
const menuOpen = ref(false)
const saving = ref(false)
const profileError = ref('')
const avatarInput = ref(null)
const avatarFile = ref(null)
const avatarPreview = ref('')
const profileForm = ref({
  username: '',
  displayName: '',
  password: '',
})

const avatarSrc = computed(
  () => user.user?.avatarUrl || '/api/avatars/default.svg',
)

function toggleMenu() {
  menuOpen.value = !menuOpen.value
}

function closeMenu() {
  menuOpen.value = false
}

function onDocClick(e) {
  const root = e.target?.closest?.('.profile-menu')
  if (!root) closeMenu()
}

onMounted(() => document.addEventListener('click', onDocClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocClick))

function openProfile() {
  closeMenu()
  profileForm.value = {
    username: user.user?.username || '',
    displayName: user.user?.displayName || '',
    password: '',
  }
  avatarFile.value = null
  avatarPreview.value = ''
  profileError.value = ''
  showProfile.value = true
}

function onAvatarPick(e) {
  const file = e.target.files?.[0]
  profileError.value = ''
  if (!file) {
    avatarFile.value = null
    avatarPreview.value = ''
    return
  }
  if (file.size > MAX_AVATAR_BYTES) {
    profileError.value = '头像不能超过 1MB'
    avatarFile.value = null
    avatarPreview.value = ''
    if (avatarInput.value) avatarInput.value.value = ''
    return
  }
  avatarFile.value = file
  avatarPreview.value = URL.createObjectURL(file)
}

async function saveProfile() {
  profileError.value = ''
  if (avatarFile.value && avatarFile.value.size > MAX_AVATAR_BYTES) {
    profileError.value = '头像不能超过 1MB'
    return
  }
  const username = profileForm.value.username.trim()
  if (!username) {
    profileError.value = '账号不能为空'
    return
  }

  saving.value = true
  try {
    const fd = new FormData()
    fd.append('username', username)
    fd.append('displayName', profileForm.value.displayName)
    if (profileForm.value.password) {
      fd.append('password', profileForm.value.password)
    }
    if (avatarFile.value) {
      fd.append('avatar', avatarFile.value)
    }
    const res = await updateMe(fd)
    user.setSession(user.accessToken, res.data)
    showProfile.value = false
  } catch (e) {
    profileError.value = e.message || '保存失败'
  } finally {
    saving.value = false
  }
}

async function onLogout() {
  closeMenu()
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
    <div class="topbar-left">
      <router-link class="brand" to="/streams">LIVE</router-link>
      <nav class="topbar-nav" aria-label="主导航">
        <router-link
          class="nav-link"
          :class="{ active: route.name === 'streams' }"
          to="/streams"
        >
          广场
        </router-link>
        <router-link
          v-if="user.isAdmin"
          class="nav-link"
          :class="{ active: route.name === 'users' }"
          to="/users"
        >
          用户
        </router-link>
        <router-link
          v-if="user.isAdmin"
          class="nav-link"
          :class="{ active: route.name === 'admin-rooms' }"
          to="/admin/rooms"
        >
          房间
        </router-link>
        <router-link
          class="nav-link"
          :class="{ active: route.name === 'publish-streams' }"
          to="/publish"
        >
          我的推流
        </router-link>
        <router-link
          class="nav-link"
          :class="{ active: route.name === 'help' }"
          to="/help"
        >
          使用文档
        </router-link>
        <router-link v-if="showBack" class="nav-link" to="/streams">返回</router-link>
      </nav>
    </div>

    <div class="topbar-right">
      <input
        v-if="showSearch"
        class="input topbar-search"
        type="search"
        placeholder="搜索视频流名称或创建者"
        :value="search"
        @input="emit('update:search', $event.target.value)"
      />
      <div class="profile-menu">
        <button class="profile-chip" type="button" title="账号菜单" @click.stop="toggleMenu">
          <img class="avatar" :src="avatarSrc" alt="" />
          <span class="muted profile-name">{{ user.user?.displayName || user.user?.username }}</span>
        </button>
        <div v-if="menuOpen" class="profile-dropdown" role="menu">
          <button class="dropdown-item" type="button" role="menuitem" @click="openProfile">
            编辑资料
          </button>
          <button class="dropdown-item" type="button" role="menuitem" @click="onLogout">
            退出
          </button>
        </div>
      </div>
    </div>
  </header>

  <div v-if="showProfile" class="dialog-mask" @click.self="showProfile = false">
    <div class="dialog">
      <h2 class="page-title" style="margin-bottom: 12px; font-size: 22px">编辑资料</h2>
      <form @submit.prevent="saveProfile">
        <div class="form-row avatar-row">
          <label>头像</label>
          <div class="avatar-edit">
            <img
              class="avatar avatar-lg"
              :src="avatarPreview || avatarSrc"
              alt=""
            />
            <div>
              <input
                ref="avatarInput"
                class="input"
                type="file"
                accept="image/jpeg,image/png,image/webp,image/gif,image/svg+xml"
                @change="onAvatarPick"
              />
              <p class="muted" style="margin: 6px 0 0; font-size: 12px">保存时校验，不超过 1MB</p>
            </div>
          </div>
        </div>
        <div class="form-row">
          <label>账号</label>
          <input v-model="profileForm.username" class="input" maxlength="32" required />
        </div>
        <div class="form-row">
          <label>展示名</label>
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
        <p v-if="user.canPublish" class="muted" style="font-size: 12px; margin: 0 0 12px">
          推流 IP / 密钥请到「我的推流」管理。
        </p>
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

<style scoped>
.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.topbar-left {
  flex: 1 1 auto;
}

.topbar-right {
  margin-left: auto;
  justify-content: flex-end;
}

.topbar-nav {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.nav-link {
  display: inline-flex;
  align-items: center;
  min-height: 36px;
  padding: 6px 12px;
  border-radius: 999px;
  color: rgba(255, 255, 255, 0.78);
  border: 1px solid transparent;
}

.nav-link:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}

.nav-link.active {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.16);
  color: #fff;
}

.profile-menu {
  position: relative;
}

.profile-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  padding: 0;
  min-height: 44px;
}

.profile-chip:hover .avatar {
  border-color: rgba(255, 255, 255, 0.45);
}

.profile-dropdown {
  position: absolute;
  right: 0;
  top: calc(100% + 6px);
  min-width: 140px;
  padding: 6px;
  border-radius: 12px;
  background: rgba(18, 18, 22, 0.95);
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
  backdrop-filter: blur(16px);
  z-index: 30;
}

.dropdown-item {
  display: block;
  width: 100%;
  text-align: left;
  border: none;
  border-radius: 8px;
  padding: 10px 12px;
  min-height: 40px;
  cursor: pointer;
  color: #fff;
  background: transparent;
}

.dropdown-item:hover {
  background: rgba(255, 255, 255, 0.1);
}

.avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  object-fit: cover;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.18);
}

.avatar-lg {
  width: 72px;
  height: 72px;
}

.avatar-edit {
  display: flex;
  align-items: center;
  gap: 14px;
}

.avatar-row input[type='file'] {
  padding: 8px;
}

.key-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.key-row .input {
  flex: 1;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
}

@media (max-width: 767px) {
  .profile-name {
    display: none;
  }
}
</style>
