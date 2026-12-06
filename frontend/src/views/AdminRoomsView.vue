<script setup>
import { onMounted, ref, watch } from 'vue'
import AppTopBar from '../components/AppTopBar.vue'
import {
  deleteStream,
  getStream,
  listMediaPaths,
  listStreams,
  updateStream,
} from '../api/streams'
import { regeneratePublishKey } from '../api/auth'
import { useUserStore } from '../stores/user'

const user = useUserStore()
const q = ref('')
const rooms = ref([])
const error = ref('')
const loading = ref(false)
const showConfig = ref(false)
const saving = ref(false)
const mediaPaths = ref([])
const mediaLoading = ref(false)
const mediaError = ref('')
const selectedPath = ref('')
const copyBusy = ref(false)
const copyHint = ref('')
let timer = null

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
    rooms.value = res.data || []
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
    copyHint.value = '请先填写或选择推流名称'
    return
  }
  copyBusy.value = true
  try {
    const key = await ensurePublishKey()
    if (!key) {
      copyHint.value = '没有推流密钥'
      return
    }
    const text = `${name}?pass=${key}`
    await navigator.clipboard.writeText(text)
    copyHint.value = `已复制：${text}（使用当前登录账号的推流密钥）`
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
  if (!confirm('确定删除该房间？')) return
  try {
    await deleteStream(form.value.id)
    showConfig.value = false
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function toggleEnabled(s) {
  try {
    await updateStream(s.id, { enabled: !s.enabled })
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

function ownerAvatar(s) {
  return s?.creatorAvatarUrl || '/api/avatars/default.svg'
}
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page">
      <div class="page-toolbar">
        <h2 class="page-title">房间管理</h2>
        <button class="btn" type="button" :disabled="loading" @click="load">
          {{ loading ? '刷新中…' : '刷新' }}
        </button>
      </div>
      <div class="glass-panel" style="padding: 12px; margin-bottom: 16px">
        <input v-model="q" class="input" placeholder="搜索房间名 / 房主" />
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <div class="glass-panel">
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>房间</th>
                <th>房主</th>
                <th>绑定路径</th>
                <th>推流名称</th>
                <th>在线</th>
                <th>状态</th>
                <th>更新时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in rooms" :key="s.id">
                <td>
                  <div class="room-name">{{ s.name }}</div>
                  <div class="muted mono">{{ s.id }}</div>
                </td>
                <td>
                  <div class="owner-cell">
                    <img class="owner-avatar" :src="ownerAvatar(s)" alt="" />
                    <span>{{ s.creatorName || '-' }}</span>
                  </div>
                </td>
                <td class="muted mono">{{ s.playPathPrefix || '-' }}</td>
                <td class="muted mono">{{ s.streamKey || '-' }}</td>
                <td>{{ s.viewerCount ?? 0 }}</td>
                <td>{{ s.enabled ? '启用' : '禁用' }}</td>
                <td class="muted">{{ s.updatedAt || '-' }}</td>
                <td class="actions">
                  <button class="btn btn-ghost" type="button" @click="openConfig(s.id)">配置</button>
                  <button class="btn btn-ghost" type="button" @click="toggleEnabled(s)">
                    {{ s.enabled ? '禁用' : '启用' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <p v-if="!loading && !rooms.length" class="muted">暂无房间</p>
    </main>

    <div v-if="showConfig" class="dialog-mask" @click.self="showConfig = false">
      <div class="dialog">
        <h3>配置房间</h3>
        <p class="muted" style="font-size: 13px">管理员可改任意房间。播放密码留空表示不修改。</p>
        <div class="form-row">
          <label>名称</label>
          <input v-model="form.name" class="input" />
        </div>
        <div class="form-row">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px">
            <label style="margin: 0">选择已接入流</label>
            <button
              class="btn btn-ghost"
              type="button"
              style="min-height: 36px; padding: 6px 12px"
              :disabled="mediaLoading"
              @click="loadMediaPaths"
            >
              {{ mediaLoading ? '刷新中…' : '刷新列表' }}
            </button>
          </div>
          <select v-model="selectedPath" class="input" @change="applySelectedPath">
            <option value="">请选择 MediaMTX 路径</option>
            <option v-for="p in mediaPaths" :key="p.name" :value="p.name">{{ pathLabel(p) }}</option>
          </select>
          <p v-if="mediaError" class="error" style="margin-top: 6px">{{ mediaError }}</p>
        </div>
        <div class="form-row">
          <label>播放路径 playPathPrefix</label>
          <input v-model="form.playPathPrefix" class="input" />
        </div>
        <div class="form-row">
          <label>推流服务器 ingestUrl</label>
          <input v-model="form.ingestUrl" class="input" />
        </div>
        <div class="form-row">
          <label>推流名称</label>
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <input v-model="form.streamKey" class="input" style="flex: 1; min-width: 160px" />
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
            复制内容形如 <code>movie?pass=xxxxxxxx</code>。管理员页使用<strong>当前登录账号</strong>的推流密钥。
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
.room-name {
  font-weight: 600;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  word-break: break-all;
}

.owner-cell {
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
  background: rgba(255, 255, 255, 0.12);
}

.actions {
  white-space: nowrap;
}
</style>
