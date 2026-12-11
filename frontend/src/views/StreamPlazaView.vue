<script setup>
// 视频流广场：进房与房间配置。
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import {
  createStream,
  deleteStream,
  getStream,
  listStreams,
  playStream,
  updateStream,
} from '../api/streams'
import { listPublishStreams } from '../api/publishStreams'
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
const publishOptions = ref([])
const publishLoading = ref(false)

const showJoin = ref(false)
const joining = ref(false)
const joinError = ref('')
const joinPassword = ref('')
const joinTarget = ref(null)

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
  return `${p.name} · ${p.streamKey} · ${p.publishIp}`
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
  if (!confirm('确定删除该视频流？')) return
  try {
    await deleteStream(form.value.id)
    showConfig.value = false
    await load()
  } catch (e) {
    error.value = e.message
  }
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
        <h3>配置房间</h3>
        <p class="muted" style="font-size: 13px">
          绑定「我的推流」里的一条记录；播放路径自动为 <code>/live/{streamKey}</code>。OBS 密钥请在推流页复制。
        </p>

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
          <p v-if="!publishLoading && !publishOptions.length" class="muted" style="font-size: 12px; margin: 6px 0 0">
            暂无已激活推流。请到「我的推流」新建并用 OBS 推流通过抽检（activated）。
          </p>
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
