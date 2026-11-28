<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import Player from '../components/Player.vue'
import { playStream, refreshPlay } from '../api/streams'

const route = useRoute()
const streamId = computed(() => route.params.id)

const password = ref('')
const error = ref('')
const loading = ref(false)
const playInfo = ref(null)
const sessionKey = computed(() => `ls_play_session_${streamId.value}`)

let refreshTimer = null

function clearTimer() {
  if (refreshTimer) {
    clearTimeout(refreshTimer)
    refreshTimer = null
  }
}

function scheduleRefresh() {
  clearTimer()
  const info = playInfo.value
  if (!info?.playSessionToken || !info.refreshAfter) return
  refreshTimer = setTimeout(async () => {
    try {
      const res = await refreshPlay(streamId.value, info.playSessionToken)
      playInfo.value = res.data
      if (res.data.playSessionToken) {
        sessionStorage.setItem(sessionKey.value, res.data.playSessionToken)
      }
      scheduleRefresh()
    } catch (e) {
      error.value = e.message
      if (e.code === 40100) return
      playInfo.value = null
      sessionStorage.removeItem(sessionKey.value)
    }
  }, (info.refreshAfter || 480) * 1000)
}

async function enter() {
  error.value = ''
  loading.value = true
  try {
    const res = await playStream(streamId.value, password.value)
    playInfo.value = res.data
    sessionStorage.setItem(sessionKey.value, res.data.playSessionToken)
    scheduleRefresh()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  const existing = sessionStorage.getItem(sessionKey.value)
  if (existing) {
    refreshPlay(streamId.value, existing)
      .then((res) => {
        playInfo.value = res.data
        sessionStorage.setItem(sessionKey.value, res.data.playSessionToken)
        scheduleRefresh()
      })
      .catch(() => {
        sessionStorage.removeItem(sessionKey.value)
      })
  }
})

onBeforeUnmount(clearTimer)
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page" style="max-width: 960px">
      <div class="glass-panel" style="padding: 16px">
        <template v-if="!playInfo">
          <h2 class="page-title" style="margin-bottom: 8px">输入播放密码</h2>
          <form style="max-width: 420px" @submit.prevent="enter">
            <div class="form-row">
              <label>播放密码</label>
              <input v-model="password" class="input" type="password" required />
            </div>
            <p v-if="error" class="error">{{ error }}</p>
            <button class="btn btn-primary" type="submit" :disabled="loading">进入播放</button>
          </form>
        </template>
        <template v-else>
          <h2 class="page-title" style="margin-top: 0">{{ playInfo.name }}</h2>
          <p class="muted">状态：{{ playInfo.status }} · 单路 1080p</p>
          <p v-if="error" class="error">{{ error }}</p>
          <Player v-if="playInfo.playUrl" :play-url="playInfo.playUrl" />
          <p v-else class="muted">未配置播放路径或暂不可播（请管理员设置 playPathPrefix，并确保流媒体已出 HLS）</p>
          <button class="btn" style="margin-top: 12px" type="button" @click="playInfo = null; clearTimer()">退出房间</button>
        </template>
      </div>
    </main>
  </div>
</template>
