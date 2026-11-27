<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import { createStream, deleteStream, getStream, listStreams, updateStream } from '../api/streams'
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

function openPlay(id) {
  router.push(`/streams/${id}/play`)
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
    showConfig.value = true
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
</script>

<template>
  <div>
    <AppTopBar v-model:search="q" show-search />
    <main class="page">
      <div style="display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 16px">
        <h2 style="margin: 0">视频流广场</h2>
        <button v-if="user.isAdmin" class="btn btn-primary" type="button" @click="onCreate">创建视频流</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="loading" class="muted">加载中…</p>
      <div v-else class="grid">
        <article v-for="s in streams" :key="s.id" class="card">
          <div class="thumb" role="button" tabindex="0" @click="openPlay(s.id)" @keydown.enter="openPlay(s.id)">
            {{ s.enabled ? 'LIVE' : 'OFF' }}
          </div>
          <div style="padding: 12px">
            <h3 style="margin: 0 0 6px; font-size: 16px; cursor: pointer" @click="openPlay(s.id)">{{ s.name }}</h3>
            <p class="muted" style="margin: 0 0 10px; font-size: 13px">{{ s.creatorName }}</p>
            <button v-if="user.isAdmin" class="btn btn-ghost" type="button" @click="openConfig(s.id)">配置</button>
          </div>
        </article>
      </div>
      <p v-if="!loading && !streams.length" class="muted">暂无视频流</p>
    </main>

    <div v-if="showConfig" class="dialog-mask" @click.self="showConfig = false">
      <div class="dialog">
        <h3>配置视频流</h3>
        <p class="muted" style="font-size: 13px">默认播放密码为 123456，建议修改。留空密码字段表示不改。</p>
        <div class="form-row">
          <label>名称</label>
          <input v-model="form.name" class="input" />
        </div>
        <div class="form-row">
          <label>推流服务器 ingestUrl</label>
          <input v-model="form.ingestUrl" class="input" placeholder="rtmp://host/live" />
        </div>
        <div class="form-row">
          <label>串流密钥 streamKey</label>
          <input v-model="form.streamKey" class="input" />
        </div>
        <div class="form-row">
          <label>播放路径前缀 playPathPrefix</label>
          <input v-model="form.playPathPrefix" class="input" placeholder="/live/movie_room_1" />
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
