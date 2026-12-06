<script setup>
import { onMounted, ref, watch } from 'vue'
import AppTopBar from '../components/AppTopBar.vue'
import { createUser, deleteUser, listUsers, regenerateUserPublishKey, updateUser } from '../api/users'

const q = ref('')
const users = ref([])
const error = ref('')
const loading = ref(false)
const showForm = ref(false)
const editingId = ref('')
const saving = ref(false)
let timer = null

const form = ref({
  username: '',
  password: '',
  displayName: '',
  role: 'user',
  allowedIpsText: '',
  canPublish: false,
  publishIpsText: '',
  enabled: true,
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await listUsers(q.value.trim())
    users.value = res.data || []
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

function openCreate() {
  editingId.value = ''
  form.value = {
    username: '',
    password: '',
    displayName: '',
    role: 'user',
    allowedIpsText: '',
    canPublish: false,
    publishIpsText: '',
    enabled: true,
  }
  showForm.value = true
}

function openEdit(u) {
  editingId.value = u.id
  form.value = {
    username: u.username,
    password: '',
    displayName: u.displayName || '',
    role: u.role,
    allowedIpsText: (u.allowedIps || []).join(', '),
    canPublish: !!u.canPublish,
    publishIpsText: (u.publishIps || [])[0] || '',
    enabled: u.enabled,
  }
  showForm.value = true
}

function parseIps(text) {
  return text
    .split(/[\s,]+/)
    .map((s) => s.trim())
    .filter(Boolean)
}

function parsePublishIp(text) {
  const ips = parseIps(text)
  if (ips.length > 1) {
    throw new Error('推流 IP 只能填写一个')
  }
  return ips
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    const allowedIps = parseIps(form.value.allowedIpsText)
    const publishIps = parsePublishIp(form.value.publishIpsText)
    if (editingId.value) {
      const payload = {
        displayName: form.value.displayName,
        role: form.value.role,
        allowedIps,
        canPublish: form.value.role === 'admin' ? true : form.value.canPublish,
        publishIps,
        enabled: form.value.enabled,
      }
      if (form.value.password) payload.password = form.value.password
      await updateUser(editingId.value, payload)
    } else {
      await createUser({
        username: form.value.username.trim(),
        password: form.value.password,
        displayName: form.value.displayName,
        role: form.value.role,
        allowedIps,
        canPublish: form.value.role === 'admin' ? true : form.value.canPublish,
        publishIps,
        enabled: form.value.enabled,
      })
    }
    showForm.value = false
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

async function remove(u) {
  if (!confirm(`删除用户 ${u.username}？`)) return
  try {
    await deleteUser(u.id)
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function genKey(u) {
  if (!u.canPublish) {
    error.value = '请先允许推流'
    return
  }
  if (!confirm(`为 ${u.username} 生成新推流密钥？旧密钥将失效。`)) return
  try {
    await regenerateUserPublishKey(u.id)
    await load()
  } catch (e) {
    error.value = e.message
  }
}
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page">
      <div class="page-toolbar">
        <h2 class="page-title">用户管理</h2>
        <button class="btn btn-primary" type="button" @click="openCreate">创建用户</button>
      </div>
      <div class="glass-panel" style="padding: 12px; margin-bottom: 16px">
        <input v-model="q" class="input" placeholder="搜索用户名 / 展示名" />
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <div class="glass-panel">
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th></th>
                <th>用户名</th>
                <th>展示名</th>
                <th>角色</th>
                <th>推流</th>
                <th>推流 IP</th>
                <th>推流密钥</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in users" :key="u.id">
                <td>
                  <img
                    class="user-avatar"
                    :src="u.avatarUrl || '/api/avatars/default.svg'"
                    alt=""
                  />
                </td>
                <td>{{ u.username }}</td>
                <td>{{ u.displayName }}</td>
                <td>{{ u.role }}</td>
                <td>{{ u.canPublish ? '允许' : '否' }}</td>
                <td class="muted">{{ (u.publishIps || []).join(', ') || '-' }}</td>
                <td class="muted key-cell">{{ u.publishKey || '-' }}</td>
                <td>{{ u.enabled ? '启用' : '禁用' }}</td>
                <td>
                  <button class="btn btn-ghost" type="button" @click="openEdit(u)">编辑</button>
                  <button
                    v-if="u.canPublish"
                    class="btn btn-ghost"
                    type="button"
                    @click="genKey(u)"
                  >
                    生成密钥
                  </button>
                  <button class="btn" type="button" @click="remove(u)">删除</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <p v-if="!loading && !users.length" class="muted">暂无用户</p>
    </main>

    <div v-if="showForm" class="dialog-mask" @click.self="showForm = false">
      <div class="dialog">
        <h3>{{ editingId ? '编辑用户' : '创建用户' }}</h3>
        <div v-if="!editingId" class="form-row">
          <label>用户名</label>
          <input v-model="form.username" class="input" required />
        </div>
        <div class="form-row">
          <label>{{ editingId ? '新密码（不改留空）' : '密码' }}</label>
          <input v-model="form.password" class="input" type="password" :required="!editingId" />
        </div>
        <div class="form-row">
          <label>展示名</label>
          <input v-model="form.displayName" class="input" />
        </div>
        <div class="form-row">
          <label>角色</label>
          <select v-model="form.role" class="input">
            <option value="user">user</option>
            <option value="admin">admin</option>
          </select>
        </div>
        <div class="form-row">
          <label>allowedIps（登录预留，逗号分隔）</label>
          <input v-model="form.allowedIpsText" class="input" placeholder="203.0.113.10, 10.0.0.0/8" />
        </div>
        <div class="form-row">
          <label>
            <input v-model="form.canPublish" type="checkbox" :disabled="form.role === 'admin'" />
            允许推流 / 创建房间
          </label>
        </div>
        <div class="form-row">
          <label>公网推流 IP（仅一个）</label>
          <input
            v-model="form.publishIpsText"
            class="input"
            placeholder="203.0.113.10"
            :disabled="form.role !== 'admin' && !form.canPublish"
          />
        </div>
        <div class="form-row">
          <label><input v-model="form.enabled" type="checkbox" /> 启用</label>
        </div>
        <div style="display: flex; gap: 8px">
          <button class="btn btn-primary" type="button" :disabled="saving" @click="save">保存</button>
          <button class="btn" type="button" @click="showForm = false">取消</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  object-fit: cover;
  vertical-align: middle;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.16);
}

.key-cell {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
}
</style>
