<script setup>
// 管理员房间列表与绑定推流配置。
import { onMounted, ref, watch } from 'vue'
import AppTopBar from '../components/AppTopBar.vue'
import { deleteStream, getStream, listStreams, updateStream } from '../api/streams'
import { listPublishStreams } from '../api/publishStreams'

const q = ref('')
const rooms = ref([])
const error = ref('')
const loading = ref(false)
const showConfig = ref(false)
const saving = ref(false)
const publishOptions = ref([])
const publishLoading = ref(false)
let timer = null

const form = ref({
  id: '',
  name: '',
  publishStreamId: '',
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

async function loadPublishOptions() {
  publishLoading.value = true
  try {
    const res = await listPublishStreams('', 'activated')
    publishOptions.value = res.data || []
  } catch (e) {
    publishOptions.value = []
    error.value = e.message || '无法加载推流列表'
  } finally {
    publishLoading.value = false
  }
}

function selectedPublishLabel(p) {
  const state = p.enabled === false ? '停用' : '可用'
  return `${p.name} · ${p.streamKey} · ${p.ownerName || '-'} · ${state}`
}

async function openConfig(id) {
  try {
    const res = await getStream(id)
    const s = res.data
    form.value = {
      id: s.id,
      name: s.name || '',
      publishStreamId: s.publishStreamId || '',
      playPassword: '',
      enabled: !!s.enabled,
    }
    showConfig.value = true
    await loadPublishOptions()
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
      publishStreamId: form.value.publishStreamId || '',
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
                <th>绑定推流</th>
                <th>播放路径</th>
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
                <td class="muted">{{ s.publishStreamName || s.streamKey || '-' }}</td>
                <td class="muted mono">{{ s.playPathPrefix || '-' }}</td>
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
        <p class="muted" style="font-size: 13px">绑定推流表记录；播放密码留空表示不修改。</p>
        <div class="form-row">
          <label>名称</label>
          <input v-model="form.name" class="input" />
        </div>
        <div class="form-row">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px">
            <label style="margin: 0">绑定推流</label>
            <button
              class="btn btn-ghost"
              type="button"
              style="min-height: 36px; padding: 6px 12px"
              :disabled="publishLoading"
              @click="loadPublishOptions"
            >
              {{ publishLoading ? '刷新中…' : '刷新' }}
            </button>
          </div>
          <select v-model="form.publishStreamId" class="input">
            <option value="">不绑定</option>
            <option v-for="p in publishOptions" :key="p.id" :value="p.id">
              {{ selectedPublishLabel(p) }}
            </option>
          </select>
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
