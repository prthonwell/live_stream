<script setup>
// （遗留）MediaMTX 路径/连接查看；路由已重定向到我的推流。
import { onBeforeUnmount, onMounted, ref } from 'vue'
import AppTopBar from '../components/AppTopBar.vue'
import { kickMediaPath, kickRtmpConn, listMediaPaths, listRtmpConns } from '../api/streams'

const REFRESH_MS = 3000

const paths = ref([])
const conns = ref([])
const error = ref('')
const loading = ref(false)
const kickingId = ref('')
const kickingPath = ref('')
const autoRefresh = ref(true)
let timer = null

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [pathsRes, connsRes] = await Promise.all([listMediaPaths(), listRtmpConns()])
    paths.value = pathsRes.data || []
    conns.value = connsRes.data || []
  } catch (e) {
    error.value = e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

function schedule() {
  clearInterval(timer)
  timer = null
  if (!autoRefresh.value) return
  timer = setInterval(load, REFRESH_MS)
}

onMounted(async () => {
  await load()
  schedule()
})

onBeforeUnmount(() => {
  clearInterval(timer)
})

function onToggleAuto() {
  schedule()
}

function formatBytes(n) {
  const v = Number(n) || 0
  if (v < 1024) return `${v} B`
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB`
  return `${(v / (1024 * 1024)).toFixed(1)} MB`
}

function stateLabel(state) {
  const s = (state || '').toLowerCase()
  if (s === 'publish') return '推流中'
  if (s === 'read') return '拉取'
  if (s === 'idle') return '空闲'
  return state || '-'
}

function pathState(p) {
  if (p.ready) return '就绪'
  if (p.online) return '在线'
  return '空闲'
}

function connLabel(c) {
  const path = c.path || '未绑定'
  const ip = c.remoteIp || c.remoteAddr || '-'
  return `${stateLabel(c.state)} · ${path} · ${ip}`
}

async function onKick(c) {
  if (!c?.id) return
  if (!confirm(`确定断开该 RTMP 连接？\n${connLabel(c)}`)) return
  kickingId.value = c.id
  error.value = ''
  try {
    await kickRtmpConn(c.id)
    await load()
  } catch (e) {
    error.value = e.message || '断开失败'
  } finally {
    kickingId.value = ''
  }
}

async function onKickPath(p) {
  if (!p?.name) return
  if (!confirm(`确定断开路径「${p.name}」当前推流？`)) return
  kickingPath.value = p.name
  error.value = ''
  try {
    await kickMediaPath(p.name)
    await load()
  } catch (e) {
    error.value = e.message || '断开失败'
  } finally {
    kickingPath.value = ''
  }
}
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page">
      <div class="page-toolbar">
        <h2 class="page-title">连接流</h2>
        <div class="toolbar-actions">
          <label class="auto-toggle">
            <input v-model="autoRefresh" type="checkbox" @change="onToggleAuto" />
            自动刷新
          </label>
          <button class="btn" type="button" :disabled="loading" @click="load">
            {{ loading ? '刷新中…' : '刷新' }}
          </button>
        </div>
      </div>
      <p class="muted" style="margin-top: -8px; margin-bottom: 16px">
        查看 MediaMTX 当前路径与 RTMP 连接。可主动断开推流连接。OBS 鉴权失败时，常出现「空闲」且路径为空。
      </p>
      <p v-if="error" class="error">{{ error }}</p>

      <section class="glass-panel" style="margin-bottom: 16px">
        <div class="section-head">
          <h3 class="section-title">MediaMTX 路径（{{ paths.length }}）</h3>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>路径</th>
                <th>状态</th>
                <th>分辨率</th>
                <th>轨道</th>
                <th>推流 IP</th>
                <th>就绪时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in paths" :key="p.name">
                <td class="mono">{{ p.name }}</td>
                <td>{{ pathState(p) }}</td>
                <td class="muted">{{ p.width && p.height ? `${p.width}×${p.height}` : '-' }}</td>
                <td class="muted">{{ (p.tracks || []).join('+') || '-' }}</td>
                <td class="muted mono">{{ p.publisherIp || '-' }}</td>
                <td class="muted">{{ p.readyTime || '-' }}</td>
                <td>
                  <button
                    class="btn btn-ghost kick-btn"
                    type="button"
                    :disabled="!p.publisherIp || kickingPath === p.name"
                    :title="p.publisherIp ? '断开该路径推流' : '当前无推流'"
                    @click="onKickPath(p)"
                  >
                    {{ kickingPath === p.name ? '断开中…' : '断开推流' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="!loading && !paths.length" class="empty muted">暂无路径（无人成功推流）</p>
      </section>

      <section class="glass-panel">
        <div class="section-head">
          <h3 class="section-title">RTMP 连接（{{ conns.length }}）</h3>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>状态</th>
                <th>路径</th>
                <th>远端</th>
                <th>接收</th>
                <th>发送</th>
                <th>建立时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in conns" :key="c.id">
                <td>{{ stateLabel(c.state) }}</td>
                <td class="mono">{{ c.path || '（未绑定）' }}</td>
                <td class="muted mono">{{ c.remoteAddr || '-' }}</td>
                <td class="muted">{{ formatBytes(c.bytesReceived) }}</td>
                <td class="muted">{{ formatBytes(c.bytesSent) }}</td>
                <td class="muted">{{ c.created || '-' }}</td>
                <td>
                  <button
                    class="btn btn-ghost kick-btn"
                    type="button"
                    :disabled="!c.id || kickingId === c.id"
                    @click="onKick(c)"
                  >
                    {{ kickingId === c.id ? '断开中…' : '断开' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="!loading && !conns.length" class="empty muted">暂无 RTMP 连接</p>
      </section>
    </main>
  </div>
</template>

<style scoped>
.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.auto-toggle {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: rgba(255, 255, 255, 0.85);
  user-select: none;
}

.section-head {
  padding: 12px 12px 0;
}

.section-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  word-break: break-all;
}

.empty {
  padding: 12px 16px 16px;
  margin: 0;
}

.kick-btn {
  min-height: 36px;
  padding: 6px 12px;
  font-size: 13px;
}
</style>
