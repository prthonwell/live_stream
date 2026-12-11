<script setup>
// 进房播放、聊天与在线观众。
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import Player from '../components/Player.vue'
import { heartbeat, listChat, refreshPlay, sendChat } from '../api/streams'

const HEARTBEAT_MS = 30_000
const CHAT_POLL_MS = 2_000

const route = useRoute()
const router = useRouter()
const streamId = computed(() => route.params.id)

const error = ref('')
const loading = ref(false)
const playInfo = ref(null)
const viewerCount = ref(0)
const viewers = ref([])
const messages = ref([])
const chatDraft = ref('')
const chatError = ref('')
const chatSending = ref(false)
const chatListEl = ref(null)
const playerRef = ref(null)
const refreshing = ref(false)
const sessionKey = computed(() => `ls_play_session_${streamId.value}`)

let refreshTimer = null
let heartbeatTimer = null
let chatTimer = null
let lastChatId = ''
let chatRequesting = false

function clearRefreshTimer() {
  if (refreshTimer) {
    clearTimeout(refreshTimer)
    refreshTimer = null
  }
}

function clearHeartbeatTimer() {
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer)
    heartbeatTimer = null
  }
}

function clearChatTimer() {
  if (chatTimer) {
    clearInterval(chatTimer)
    chatTimer = null
  }
}

function clearTimers() {
  clearRefreshTimer()
  clearHeartbeatTimer()
  clearChatTimer()
}

async function scrollChatToBottom() {
  await nextTick()
  const el = chatListEl.value
  if (el) el.scrollTop = el.scrollHeight
}

function mergeMessages(incoming) {
  if (!incoming?.length) return
  const seen = new Set(messages.value.map((m) => m.id))
  let added = false
  for (const m of incoming) {
    if (seen.has(m.id)) continue
    messages.value.push(m)
    seen.add(m.id)
    added = true
  }
  if (messages.value.length) {
    lastChatId = messages.value[messages.value.length - 1].id
  }
  if (added) scrollChatToBottom()
}

async function pollChat() {
  const token = playInfo.value?.playSessionToken
  if (!token || chatRequesting) return
  chatRequesting = true
  try {
    const res = await listChat(streamId.value, token, lastChatId || undefined)
    mergeMessages(res.data?.messages || [])
  } catch (e) {
    if (e.code === 40300 || e.code === 40302) {
      error.value = e.message
      leaveRoom(false)
    }
  } finally {
    chatRequesting = false
  }
}

function startChatPoll() {
  clearChatTimer()
  lastChatId = ''
  messages.value = []
  pollChat()
  chatTimer = setInterval(pollChat, CHAT_POLL_MS)
}

async function sendHeartbeat() {
  const token = playInfo.value?.playSessionToken
  if (!token) return
  try {
    const res = await heartbeat(streamId.value, token)
    viewerCount.value = res.data?.viewerCount ?? viewerCount.value
    viewers.value = res.data?.viewers || []
  } catch (e) {
    if (e.code === 40300 || e.code === 40302) {
      error.value = e.message
      leaveRoom(false)
    }
  }
}

function startHeartbeat() {
  clearHeartbeatTimer()
  sendHeartbeat()
  heartbeatTimer = setInterval(sendHeartbeat, HEARTBEAT_MS)
}

function scheduleRefresh() {
  clearRefreshTimer()
  const info = playInfo.value
  if (!info?.playSessionToken || !info.refreshAfter) return
  refreshTimer = setTimeout(async () => {
    try {
      const res = await refreshPlay(streamId.value, info.playSessionToken)
      playInfo.value = res.data
      viewerCount.value = res.data?.viewerCount ?? viewerCount.value
      if (res.data.playSessionToken) {
        sessionStorage.setItem(sessionKey.value, res.data.playSessionToken)
      }
      scheduleRefresh()
    } catch (e) {
      error.value = e.message
      if (e.code === 40100) return
      leaveRoom(false)
    }
  }, (info.refreshAfter || 480) * 1000)
}

function applyPlayInfo(data) {
  playInfo.value = data
  viewerCount.value = data?.viewerCount ?? 0
  if (data?.playSessionToken) {
    sessionStorage.setItem(sessionKey.value, data.playSessionToken)
  }
  scheduleRefresh()
  startHeartbeat()
  startChatPoll()
}

function leaveRoom(clearError = true) {
  clearTimers()
  playInfo.value = null
  viewerCount.value = 0
  viewers.value = []
  messages.value = []
  chatDraft.value = ''
  chatError.value = ''
  lastChatId = ''
  sessionStorage.removeItem(sessionKey.value)
  if (clearError) error.value = ''
  router.push('/streams')
}

function viewerLabel(v) {
  return v.displayName || v.username || v.userId
}

function ownerName() {
  return playInfo.value?.creatorName || '房主'
}

function ownerAvatar() {
  return playInfo.value?.creatorAvatarUrl || '/api/avatars/default.svg'
}

async function onSendChat() {
  const text = chatDraft.value.trim()
  const token = playInfo.value?.playSessionToken
  if (!text || !token || chatSending.value) return
  chatSending.value = true
  chatError.value = ''
  try {
    const res = await sendChat(streamId.value, token, text)
    chatDraft.value = ''
    mergeMessages([res.data])
  } catch (e) {
    chatError.value = e.message || '发送失败'
  } finally {
    chatSending.value = false
  }
}

async function onRefreshStream() {
  const token = playInfo.value?.playSessionToken
  if (!token || refreshing.value) return
  refreshing.value = true
  error.value = ''
  try {
    const res = await refreshPlay(streamId.value, token)
    const prevUrl = playInfo.value?.playUrl
    playInfo.value = res.data
    viewerCount.value = res.data?.viewerCount ?? viewerCount.value
    if (res.data.playSessionToken) {
      sessionStorage.setItem(sessionKey.value, res.data.playSessionToken)
    }
    scheduleRefresh()
    await nextTick()
    // URL 未变时也强制重建播放器
    if (res.data?.playUrl && res.data.playUrl === prevUrl) {
      playerRef.value?.reload?.()
    } else if (res.data?.playUrl) {
      // playUrl 变化由 Player 的 watch 自动 load；再补一次 reload 更稳
      playerRef.value?.reload?.()
    }
  } catch (e) {
    error.value = e.message || '刷新失败'
    if (e.code === 40100 || e.code === 40300) {
      leaveRoom(false)
    }
  } finally {
    refreshing.value = false
  }
}

onMounted(() => {
  const existing = sessionStorage.getItem(sessionKey.value)
  if (!existing) {
    router.replace('/streams')
    return
  }
  loading.value = true
  refreshPlay(streamId.value, existing)
    .then((res) => {
      applyPlayInfo(res.data)
    })
    .catch(() => {
      sessionStorage.removeItem(sessionKey.value)
      router.replace('/streams')
    })
    .finally(() => {
      loading.value = false
    })
})

onBeforeUnmount(clearTimers)
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page" style="max-width: 960px">
      <div class="glass-panel" style="padding: 16px">
        <p v-if="loading && !playInfo" class="muted">进入房间中…</p>
        <template v-else-if="playInfo">
          <h2 class="page-title" style="margin-top: 0">{{ playInfo.name }}</h2>
          <div class="owner-row">
            <img class="owner-avatar" :src="ownerAvatar()" alt="" />
            <div style="min-width: 0">
              <div class="owner-label">房主 {{ ownerName() }}</div>
              <p class="muted" style="margin: 2px 0 0; font-size: 13px">
                状态：{{ playInfo.status }} · 在线 {{ viewerCount }} · 单路 1080p
              </p>
            </div>
          </div>
          <div class="viewer-strip" aria-label="正在观看">
            <div v-for="v in viewers" :key="v.userId" class="viewer-item" :title="viewerLabel(v)">
              <img class="viewer-avatar" :src="v.avatarUrl || '/api/avatars/default.svg'" alt="" />
              <span class="viewer-name">{{ viewerLabel(v) }}</span>
            </div>
            <p v-if="!viewers.length" class="muted" style="margin: 0; font-size: 13px">暂无其他人在看</p>
          </div>
          <p v-if="error" class="error">{{ error }}</p>
          <div v-if="playInfo.playUrl" class="player-block">
            <Player ref="playerRef" :play-url="playInfo.playUrl" />
            <div class="player-actions">
              <button
                class="btn btn-ghost"
                type="button"
                :disabled="refreshing"
                @click="onRefreshStream"
              >
                {{ refreshing ? '刷新中…' : '刷新画面' }}
              </button>
            </div>
          </div>
          <p v-else class="muted">未绑定推流或暂不可播（请在房间配置里绑定「我的推流」，并确保 MediaMTX 已出 HLS）</p>

          <section class="chat-panel" aria-label="房间聊天">
            <h3 class="chat-title">聊天</h3>
            <div ref="chatListEl" class="chat-list">
              <p v-if="!messages.length" class="muted" style="margin: 0; font-size: 13px">还没有消息</p>
              <div v-for="m in messages" :key="m.id" class="chat-row">
                <img class="chat-avatar" :src="m.avatarUrl || '/api/avatars/default.svg'" alt="" />
                <div class="chat-body">
                  <div class="chat-head">
                    <span class="chat-name">{{ m.displayName || m.username || m.userId }}</span>
                    <span class="muted chat-time">{{ m.createdAt }}</span>
                  </div>
                  <p class="chat-text">{{ m.text }}</p>
                </div>
              </div>
            </div>
            <form class="chat-compose" @submit.prevent="onSendChat">
              <input
                v-model="chatDraft"
                class="input"
                maxlength="500"
                placeholder="说点什么…"
                autocomplete="off"
              />
              <button class="btn btn-primary" type="submit" :disabled="chatSending || !chatDraft.trim()">
                发送
              </button>
            </form>
            <p v-if="chatError" class="error">{{ chatError }}</p>
          </section>

          <button class="btn" style="margin-top: 12px" type="button" @click="leaveRoom()">退出房间</button>
        </template>
      </div>
    </main>
  </div>
</template>

<style scoped>
.owner-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 8px 0 4px;
  min-width: 0;
}

.owner-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.1);
}

.owner-label {
  font-size: 14px;
  font-weight: 600;
}

.viewer-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 12px 0 16px;
}

.viewer-item {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  max-width: 220px;
  padding: 6px 10px 6px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.12);
}

.viewer-avatar,
.chat-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.1);
}

.viewer-name {
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.chat-panel {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
}

.chat-title {
  margin: 0 0 10px;
  font-size: 16px;
  font-weight: 600;
}

.chat-list {
  max-height: 280px;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 10px;
  border-radius: 12px;
  background: rgba(0, 0, 0, 0.28);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.chat-row {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.chat-body {
  min-width: 0;
  flex: 1;
}

.chat-head {
  display: flex;
  gap: 8px;
  align-items: baseline;
  flex-wrap: wrap;
}

.chat-name {
  font-size: 13px;
  font-weight: 600;
}

.chat-time {
  font-size: 11px;
}

.chat-text {
  margin: 4px 0 0;
  font-size: 14px;
  line-height: 1.4;
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-compose {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.chat-compose .input {
  flex: 1;
}

.player-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.player-actions {
  display: flex;
  gap: 8px;
}
</style>
