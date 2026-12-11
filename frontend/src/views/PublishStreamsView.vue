<script setup>
// 我的推流：配置、密钥复制、停用/启用。
import { computed, onMounted, ref } from 'vue'
import AppTopBar from '../components/AppTopBar.vue'
import {
  createPublishStream,
  deletePublishStream,
  disablePublishStream,
  enablePublishStream,
  listBitrates,
  listPublishStreams,
  listResolutions,
  regeneratePublishStreamKey,
  updatePublishStream,
} from '../api/publishStreams'
import { listUsers } from '../api/users'
import { useUserStore } from '../stores/user'

const user = useUserStore()
const items = ref([])
const resolutions = ref([])
const bitrates = ref([])
const owners = ref([])
const error = ref('')
const loading = ref(false)
const q = ref('')
const showForm = ref(false)
const saving = ref(false)
const keyBusy = ref(false)
const editingId = ref('')
const copyHint = ref('')

const canEdit = computed(() => user.isAdmin || user.user?.canPublish)

function isOwner(row) {
  return !!row?.ownerUserId && row.ownerUserId === user.user?.id
}

function canManageRow(row) {
  return user.isAdmin || isOwner(row)
}

const form = ref({
  name: '',
  publishIp: '',
  streamKey: '',
  resolution: '1080p60',
  bitrateKbps: 6000,
  ingestUrl: 'rtmp://127.0.0.1:1935/live',
  ownerUserId: '',
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [listRes, resRes, brRes] = await Promise.all([
      listPublishStreams(q.value.trim()),
      listResolutions(),
      listBitrates(),
    ])
    items.value = listRes.data || []
    resolutions.value = resRes.data || []
    bitrates.value = brRes.data || []
    if (user.isAdmin) {
      const usersRes = await listUsers()
      owners.value = (usersRes.data || []).filter((u) => u.canPublish || u.role === 'admin')
    }
  } catch (e) {
    error.value = e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)

function openCreate() {
  editingId.value = ''
  form.value = {
    name: '',
    publishIp: '127.0.0.1',
    streamKey: '',
    resolution: '1080p60',
    bitrateKbps: 6000,
    ingestUrl: 'rtmp://127.0.0.1:1935/live',
    ownerUserId: user.isAdmin ? user.user?.id || '' : '',
  }
  showForm.value = true
}

function openEdit(row) {
  editingId.value = row.id
  form.value = {
    name: row.name || '',
    publishIp: row.publishIp || '',
    streamKey: row.streamKey || '',
    resolution: row.resolution || '1080p60',
    bitrateKbps: row.bitrateKbps || 6000,
    ingestUrl: row.ingestUrl || '',
    ownerUserId: row.ownerUserId || '',
  }
  showForm.value = true
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    const payload = {
      name: form.value.name,
      publishIp: form.value.publishIp.trim(),
      streamKey: form.value.streamKey.trim(),
      resolution: form.value.resolution,
      bitrateKbps: Number(form.value.bitrateKbps),
      ingestUrl: form.value.ingestUrl.trim(),
    }
    if (user.isAdmin && form.value.ownerUserId) {
      payload.ownerUserId = form.value.ownerUserId
    }
    if (editingId.value) {
      await updatePublishStream(editingId.value, payload)
    } else {
      await createPublishStream(payload)
    }
    showForm.value = false
    await load()
  } catch (e) {
    error.value = e.message || '保存失败'
  } finally {
    saving.value = false
  }
}

async function onDelete(row) {
  if (!confirm(`确定删除推流「${row.name}」？`)) return
  try {
    await deletePublishStream(row.id)
    await load()
  } catch (e) {
    error.value = e.message || '删除失败'
  }
}

async function onDisable(row) {
  if (!confirm(`停用推流「${row.name}」？将断开当前连接。`)) return
  try {
    await disablePublishStream(row.id)
    await load()
  } catch (e) {
    error.value = e.message || '停用失败'
  }
}

async function onEnable(row) {
  try {
    await enablePublishStream(row.id)
    await load()
  } catch (e) {
    error.value = e.message || '启用失败'
  }
}

async function onRegenKey(row) {
  if (!confirm('生成新密钥后，旧 OBS 串流密钥立即失效。继续？')) return
  keyBusy.value = true
  try {
    await regeneratePublishStreamKey(row.id)
    await load()
  } catch (e) {
    error.value = e.message || '生成失败'
  } finally {
    keyBusy.value = false
  }
}

async function copyObsKey(row) {
  copyHint.value = ''
  if (!isOwner(row)) {
    copyHint.value = '仅推流所属人可复制 OBS 密钥'
    return
  }
  const text = row.obsStreamKey || ''
  if (!text) {
    copyHint.value = '暂无密钥，请先保存推流或换密钥'
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    copyHint.value = `已复制：${text}`
  } catch (_) {
    error.value = '复制失败'
  }
}

function fillLocalIp() {
  form.value.publishIp = '127.0.0.1'
}
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page">
      <div class="page-toolbar">
        <h2 class="page-title">我的推流</h2>
        <div class="toolbar-actions">
          <input
            v-model="q"
            class="input search"
            type="search"
            placeholder="搜索名称 / streamKey / IP / 所属人"
            @change="load"
            @keyup.enter="load"
          />
          <button v-if="canEdit" class="btn btn-primary" type="button" @click="openCreate">新建推流</button>
          <button class="btn" type="button" :disabled="loading" @click="load">
            {{ loading ? '刷新中…' : '刷新' }}
          </button>
        </div>
      </div>

      <p class="muted intro">
        OBS：服务器填 ingestUrl；串流密钥由所属人点「复制 OBS 密钥」得到
        <code>streamKey?pass=publishKey</code>。鉴权通过后进入抽检，合格为
        <code>activated</code> 才可被房间绑定。
        <router-link class="doc-link" to="/help?doc=obs-publish">推流说明</router-link>
      </p>
      <p v-if="!canEdit" class="muted">当前账号无推流权限，仅可查看空列表；请联系管理员开通。</p>
      <p v-if="copyHint" class="muted copy-hint">{{ copyHint }}</p>
      <p v-if="error" class="error">{{ error }}</p>

      <section class="glass-panel">
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>名称</th>
                <th>分辨率</th>
                <th>码率</th>
                <th>streamKey</th>
                <th>publishIp</th>
                <th>所属人</th>
                <th>状态</th>
                <th>说明</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in items" :key="row.id">
                <td>{{ row.name }}</td>
                <td class="muted">{{ row.resolutionLabel || row.resolution }}</td>
                <td class="muted">{{ row.bitrateKbps }} kbps</td>
                <td class="mono">{{ row.streamKey }}</td>
                <td class="mono muted">{{ row.publishIp }}</td>
                <td class="muted">{{ row.ownerName }}</td>
                <td>{{ row.statusLabel || row.status }}</td>
                <td class="muted info-cell">{{ row.info || '-' }}</td>
                <td class="actions">
                  <button
                    v-if="isOwner(row)"
                    class="linkish"
                    type="button"
                    title="复制 streamKey?pass=publishKey"
                    @click="copyObsKey(row)"
                  >
                    复制 OBS 密钥
                  </button>
                  <span v-else class="muted tiny-note">密钥仅所属人可复制</span>
                  <button
                    v-if="canManageRow(row)"
                    class="btn btn-ghost tiny"
                    type="button"
                    :disabled="keyBusy"
                    @click="onRegenKey(row)"
                  >
                    换密钥
                  </button>
                  <button
                    v-if="canManageRow(row)"
                    class="btn btn-ghost tiny"
                    type="button"
                    @click="openEdit(row)"
                  >
                    编辑
                  </button>
                  <button
                    v-if="canManageRow(row) && row.status !== 'disabled'"
                    class="btn btn-ghost tiny"
                    type="button"
                    @click="onDisable(row)"
                  >
                    停用
                  </button>
                  <button
                    v-if="canManageRow(row) && row.status === 'disabled'"
                    class="btn btn-ghost tiny"
                    type="button"
                    @click="onEnable(row)"
                  >
                    启用
                  </button>
                  <button
                    v-if="canManageRow(row)"
                    class="btn tiny"
                    type="button"
                    @click="onDelete(row)"
                  >
                    删除
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="!loading && !items.length" class="empty muted">暂无推流记录</p>
      </section>
    </main>

    <div v-if="showForm" class="dialog-mask" @click.self="showForm = false">
      <div class="dialog">
        <h3>{{ editingId ? '编辑推流' : '新建推流' }}</h3>
        <div class="form-row">
          <label>名称</label>
          <input v-model="form.name" class="input" placeholder="本机电影推流" />
        </div>
        <div class="form-row">
          <label>推流 IP（publishIp）</label>
          <div class="row-inline">
            <input v-model="form.publishIp" class="input" placeholder="127.0.0.1 或公网 IPv4" />
            <button class="btn" type="button" @click="fillLocalIp">本机</button>
          </div>
        </div>
        <div class="form-row">
          <label>streamKey</label>
          <input v-model="form.streamKey" class="input" placeholder="movie" />
        </div>
        <div class="form-row">
          <label>分辨率</label>
          <select v-model="form.resolution" class="input">
            <option v-for="r in resolutions" :key="r.value" :value="r.value">{{ r.label }}</option>
          </select>
        </div>
        <div class="form-row">
          <label>码率上限 bitrateKbps</label>
          <select v-model.number="form.bitrateKbps" class="input">
            <option v-for="b in bitrates" :key="b.value" :value="b.value">{{ b.label }}</option>
          </select>
        </div>
        <div class="form-row">
          <label>推送地址 ingestUrl</label>
          <input v-model="form.ingestUrl" class="input" placeholder="rtmp://host:1935/live" />
        </div>
        <div v-if="user.isAdmin" class="form-row">
          <label>所属人</label>
          <select v-model="form.ownerUserId" class="input">
            <option v-for="o in owners" :key="o.id" :value="o.id">
              {{ o.displayName || o.username }}
            </option>
          </select>
        </div>
        <p class="muted tip">
          新建为 init；推流鉴权通过后 testing → 抽检合格 activated。停用请用列表「停用」。
        </p>
        <div class="dialog-actions">
          <button class="btn btn-primary" type="button" :disabled="saving" @click="save">
            {{ saving ? '保存中…' : '保存' }}
          </button>
          <button class="btn" type="button" @click="showForm = false">取消</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.intro {
  margin-top: -8px;
  margin-bottom: 16px;
}

.doc-link {
  margin-left: 4px;
  color: var(--accent, #6cb6ff);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.copy-hint {
  margin-top: -8px;
  margin-bottom: 12px;
  font-size: 13px;
  word-break: break-all;
}

.linkish {
  border: none;
  background: none;
  padding: 0;
  margin: 0;
  color: var(--accent, #6cb6ff);
  font-size: 12px;
  line-height: 1.4;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.tiny-note {
  font-size: 12px;
}

.info-cell {
  max-width: 220px;
  font-size: 12px;
  word-break: break-word;
}

.toolbar-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.search {
  min-width: 220px;
  max-width: 320px;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  word-break: break-all;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tiny {
  min-height: 34px;
  padding: 4px 10px;
  font-size: 12px;
}

.empty {
  padding: 12px 16px 16px;
  margin: 0;
}

.row-inline {
  display: flex;
  gap: 8px;
}

.tip {
  font-size: 13px;
  margin-bottom: 12px;
}

.dialog-actions {
  display: flex;
  gap: 8px;
}
</style>
