<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import {
  createStream,
  deleteStream,
  getStream,
  listMediaPaths,
  listStreams,
  playStream,
  updateStream,
} from '../api/streams'
import { regeneratePublishKey } from '../api/auth'
import { useUserStore } from '../stores/user'

const user = useUserStore()
const router = useRouter()
const q = ref('')
const streams = ref([])
const error = ref('')
const loading = ref(false)
let timer = null

const showConfig = ref(false)
const saving = ref(false)
const mediaPaths = ref([])
const mediaLoading = ref(false)
const mediaError = ref('')
const selectedPath = ref('')
const copyBusy = ref(false)
const copyHint = ref('')

const showJoin = ref(false)
const joining = ref(false)
const joinError = ref('')
const joinPassword = ref('')
const joinTarget = ref(null)

const form = ref({
  id: '',
  name: '',
  ingestUrl: '',
  streamKey: '',
  playPathPrefix: '',
  playPassword: '',
  enabled: true,
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await listStreams(q.value.trim())
    streams.value = res.data || []
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

watch(q, () => {
  clearTimeout(timer)
  timer = setTimeout(load, 300)
})

onMounted(load)

function sessionKey(id) {
  return `ls_play_session_${id}`
}

function openJoin(s) {
  joinTarget.value = s
  joinPassword.value = ''
  joinError.value = ''
  showJoin.value = true
}

function closeJoin() {
  if (joining.value) return
  showJoin.value = false
  joinTarget.value = null
  joinPassword.value = ''
  joinError.value = ''
}

async function submitJoin() {
  const s = joinTarget.value
  if (!s || joining.value) return
  joining.value = true
  joinError.value = ''
  try {
    const res = await playStream(s.id, joinPassword.value)
    const token = res.data?.playSessionToken
    if (token) sessionStorage.setItem(sessionKey(s.id), token)
    showJoin.value = false
    joinTarget.value = null
    joinPassword.value = ''
    await router.push(`/streams/${s.id}/play`)
  } catch (e) {
    joinError.value = e.message || '进入失败'
  } finally {
    joining.value = false
  }
}

async function onCreate() {
  try {
    const res = await createStream({})
    await openConfig(res.data.id)
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function loadMediaPaths() {
  mediaLoading.value = true
  mediaError.value = ''
  try {
    const res = await listMediaPaths()
    mediaPaths.value = res.data || []
  } catch (e) {
    mediaPaths.value = []
    mediaError.value = e.message || '无法获取 MediaMTX 流列表'
  } finally {
    mediaLoading.value = false
  }
}

function applySelectedPath() {
  const item = mediaPaths.value.find((p) => p.name === selectedPath.value)
  if (!item) return
  form.value.playPathPrefix = item.playPathPrefix || ''
  form.value.streamKey = item.streamKey || ''
  form.value.ingestUrl = item.ingestUrl || form.value.ingestUrl
  if (!form.value.name || form.value.name === '未命名直播') {
    form.value.name = item.streamKey || item.name || form.value.name
  }
  copyHint.value = ''
}

async function ensurePublishKey() {
  let key = user.user?.publishKey || ''
  if (key) return key
  const res = await regeneratePublishKey()
  user.setSession(user.accessToken, res.data)
  return res.data?.publishKey || ''
}

async function copyObsStreamKey() {
  copyHint.value = ''
  const name = (form.value.streamKey || '').trim()
  if (!name) {
    copyHint.value = '请先选择已接入流，得到推流名称'
    return
  }
  copyBusy.value = true
  try {
    const key = await ensurePublishKey()
    if (!key) {
      copyHint.value = '没有推流密钥，请先在资料里生成'
      return
    }
    const text = `${name}?pass=${key}`
    await navigator.clipboard.writeText(text)
    copyHint.value = `已复制：${text}`
  } catch (e) {
    copyHint.value = e.message || '复制失败'
  } finally {
    copyBusy.value = false
  }
}

async function openConfig(id) {
  try {
    const res = await getStream(id)
    const s = res.data
    form.value = {
      id: s.id,
      name: s.name || '',
      ingestUrl: s.ingestUrl || '',
      streamKey: s.streamKey || '',
      playPathPrefix: s.playPathPrefix || '',
      playPassword: '',
      enabled: !!s.enabled,
    }
    selectedPath.value = (s.playPathPrefix || '').replace(/^\//, '')
    showConfig.value = true
    await loadMediaPaths()
    if (selectedPath.value && mediaPaths.value.some((p) => p.name === selectedPath.value)) {
      // keep current selection
    } else if (mediaPaths.value.length === 1 && !form.value.playPathPrefix) {
      selectedPath.value = mediaPaths.value[0].name
      applySelectedPath()
    }
  } catch (e) {
    error.value = e.message
  }
}

async function saveConfig() {
  saving.value = true
  error.value = ''
  try {
    const payload = {
      name: form.value.name,
      ingestUrl: form.value.ingestUrl || null,
      streamKey: form.value.streamKey || null,
      playPathPrefix: form.value.playPathPrefix || null,
      enabled: form.value.enabled,
    }
    if (form.value.playPassword) {
      payload.playPassword = form.value.playPassword
    }
    await updateStream(form.value.id, payload)
    showConfig.value = false
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

async function onDelete() {
  if (!confirm('确定删除该视频流？')) return
  try {
    await deleteStream(form.value.id)
    showConfig.value = false
    await load()
  } catch (e) {
    error.value = e.message
  }
}

function pathLabel(p) {
  const size = p.width && p.height ? `${p.width}×${p.height}` : ''
  const state = p.ready ? '推流中' : p.online ? '在线' : '空闲'
  const tracks = (p.tracks || []).join('+')
  const ip = p.publisherIp ? `IP ${p.publisherIp}` : ''
  return [p.name, state, size, tracks, ip].filter(Boolean).join(' · ')
}

function ownerName(s) {
  return s?.creatorName || '房主'
}

function ownerAvatar(s) {
  return s?.creatorAvatarUrl || '/api/avatars/default.svg'
}
</script>

<template>
  <div>
    <AppTopBar v-model:search="q" show-search />
    <main class="page">
      <div class="page-toolbar">
        <h2 class="page-title">视频流广场</h2>
        <button v-if="user.canPublish" class="btn btn-primary" type="button" @click="onCreate">创建房间</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="loading" class="muted">加载中…</p>
      <div v-else class="grid">
        <article v-for="s in streams" :key="s.id" class="card">
          <div class="thumb" role="button" tabindex="0" @click="openJoin(s)" @keydown.enter="openJoin(s)">
            {{ s.enabled ? 'LIVE' : 'OFF' }}
          </div>
          <div style="padding: 12px">
            <h3 style="margin: 0 0 8px; font-size: 16px; cursor: pointer" @click="openJoin(s)">{{ s.name }}</h3>
            <div class="owner-row">
              <img class="owner-avatar" :src="ownerAvatar(s)" alt="" />
              <span class="muted owner-name">{{ ownerName(s) }}</span>
            </div>
            <button
              v-if="user.isAdmin || s.creatorUserId === user.user?.id"
              class="btn btn-ghost"
              type="button"
              style="margin-top: 10px"
              @click="openConfig(s.id)"
            >
              配置
            </button>
          </div>
        </article>
      </div>
      <p v-if="!loading && !streams.length" class="muted">暂无视频流</p>
    </main>

    <div v-if="showJoin" class="dialog-mask" @click.self="closeJoin">
      <div class="dialog" style="max-width: 420px">
        <h3 style="margin-top: 0">进入房间</h3>
        <div v-if="joinTarget" class="owner-row" style="margin-bottom: 14px">
          <img class="owner-avatar" :src="ownerAvatar(joinTarget)" alt="" />
          <div style="min-width: 0">
            <div style="font-weight: 600">{{ joinTarget.name }}</div>
            <div class="muted" style="font-size: 13px">房主 {{ ownerName(joinTarget) }}</div>
          </div>
        </div>
        <form @submit.prevent="submitJoin">
          <div class="form-row">
            <label>播放密码</label>
            <input
              v-model="joinPassword"
              class="input"
              type="password"
              required
              autofocus
              autocomplete="current-password"
            />
          </div>
          <p v-if="joinError" class="error">{{ joinError }}</p>
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <button class="btn btn-primary" type="submit" :disabled="joining">
              {{ joining ? '进入中…' : '进入播放' }}
            </button>
            <button class="btn" type="button" :disabled="joining" @click="closeJoin">取消</button>
          </div>
        </form>
      </div>
    </div>

    <div v-if="showConfig" class="dialog-mask" @click.self="showConfig = false">
      <div class="dialog">
        <h3>配置视频流</h3>
        <p class="muted" style="font-size: 13px">
          选择你正在推送的流。OBS 里填 <code>推流名称?pass=推流密钥</code>。播放密码留空表示不修改。
        </p>

        <div class="form-row">
          <label>名称</label>
          <input v-model="form.name" class="input" />
        </div>

        <div class="form-row">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px">
            <label style="margin: 0">选择已接入流</label>
            <button class="btn btn-ghost" type="button" style="min-height: 36px; padding: 6px 12px" :disabled="mediaLoading" @click="loadMediaPaths">
              {{ mediaLoading ? '刷新中…' : '刷新列表' }}
            </button>
          </div>
          <select v-model="selectedPath" class="input" @change="applySelectedPath">
            <option value="">请选择 MediaMTX 路径</option>
            <option v-for="p in mediaPaths" :key="p.name" :value="p.name">{{ pathLabel(p) }}</option>
          </select>
          <p v-if="mediaError" class="error" style="margin-top: 6px">{{ mediaError }}</p>
          <p v-else-if="!mediaLoading && !mediaPaths.length" class="muted" style="font-size: 12px; margin: 6px 0 0">
            暂无路径。请先用 OBS 推流到 MediaMTX，再点刷新。
          </p>
        </div>

        <div class="form-row">
          <label>播放路径 playPathPrefix</label>
          <input v-model="form.playPathPrefix" class="input" readonly />
          <p class="muted" style="font-size: 12px; margin: 6px 0 0">自动填充；播放入口为该前缀下的 index.m3u8</p>
        </div>
        <div class="form-row">
          <label>推流服务器 ingestUrl</label>
          <input v-model="form.ingestUrl" class="input" readonly />
        </div>
        <div class="form-row">
          <label>推流名称</label>
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <input v-model="form.streamKey" class="input" readonly style="flex: 1; min-width: 160px" />
            <button
              class="btn btn-primary"
              type="button"
              :disabled="copyBusy || !form.streamKey"
              @click="copyObsStreamKey"
            >
              {{ copyBusy ? '复制中…' : '复制 OBS 串流密钥' }}
            </button>
          </div>
          <p class="muted" style="font-size: 12px; margin: 6px 0 0">
            复制内容形如 <code>movie?pass=xxxxxxxx</code>，粘贴到 OBS「串流密钥」即可。
          </p>
          <p v-if="copyHint" class="muted" style="font-size: 12px; margin: 6px 0 0">{{ copyHint }}</p>
        </div>

        <div class="form-row">
          <label>播放密码（可选，不改请留空）</label>
          <input v-model="form.playPassword" class="input" type="password" />
        </div>
        <div class="form-row">
          <label><input v-model="form.enabled" type="checkbox" /> 启用</label>
        </div>
        <div style="display: flex; gap: 8px; flex-wrap: wrap">
          <button class="btn btn-primary" type="button" :disabled="saving" @click="saveConfig">保存</button>
          <button class="btn" type="button" @click="showConfig = false">取消</button>
          <button class="btn btn-ghost" type="button" @click="onDelete">删除</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.owner-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.owner-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.1);
}

.owner-name {
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}
</style>
