<script setup>
// 站内使用文档（Markdown）浏览。
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import { renderMarkdown } from '../utils/markdown'

const route = useRoute()
const router = useRouter()

const modules = import.meta.glob('../docs/*.md', {
  eager: true,
  query: '?raw',
  import: 'default',
})

const TITLE_MAP = {
  'getting-started.md': '快速开始',
  'obs-publish.md': 'OBS 推流',
  'watch-and-chat.md': '观看与聊天',
}

const files = computed(() =>
  Object.keys(modules)
    .map((path) => {
      const name = path.split('/').pop()
      return {
        path,
        name,
        title: TITLE_MAP[name] || name.replace(/\.md$/i, ''),
      }
    })
    .sort((a, b) => a.name.localeCompare(b.name)),
)

function resolveDocName(raw) {
  const value = String(raw || '').trim()
  if (!value) return ''
  const withExt = value.endsWith('.md') ? value : `${value}.md`
  return files.value.some((f) => f.name === withExt) ? withExt : ''
}

const activeName = ref(
  resolveDocName(route.query.doc) || files.value[0]?.name || '',
)

watch(
  () => route.query.doc,
  (doc) => {
    const name = resolveDocName(doc)
    if (name) activeName.value = name
  },
)

watch(
  files,
  (list) => {
    if (!list.some((f) => f.name === activeName.value)) {
      activeName.value = list[0]?.name || ''
    }
  },
  { immediate: true },
)

function selectDoc(name) {
  activeName.value = name
  router.replace({ query: { ...route.query, doc: name.replace(/\.md$/i, '') } })
}

const activeHtml = computed(() => {
  const file = files.value.find((f) => f.name === activeName.value)
  if (!file) return '<p class="muted">暂无文档</p>'
  return renderMarkdown(modules[file.path] || '')
})
</script>

<template>
  <div>
    <AppTopBar />
    <main class="page docs-page">
      <h2 class="page-title" style="margin-bottom: 16px">使用文档</h2>
      <div class="docs-layout glass-panel">
        <aside class="docs-nav" aria-label="文档目录">
          <button
            v-for="f in files"
            :key="f.name"
            type="button"
            class="docs-nav-item"
            :class="{ active: f.name === activeName }"
            @click="selectDoc(f.name)"
          >
            {{ f.title }}
          </button>
        </aside>
        <article class="docs-body md-body" v-html="activeHtml" />
      </div>
    </main>
  </div>
</template>

<style scoped>
.docs-layout {
  display: grid;
  grid-template-columns: minmax(140px, 220px) 1fr;
  min-height: 420px;
  overflow: hidden;
}

.docs-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px;
  border-right: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(0, 0, 0, 0.2);
}

.docs-nav-item {
  text-align: left;
  border: none;
  border-radius: 10px;
  padding: 10px 12px;
  min-height: 40px;
  cursor: pointer;
  color: rgba(255, 255, 255, 0.82);
  background: transparent;
}

.docs-nav-item:hover {
  background: rgba(255, 255, 255, 0.08);
}

.docs-nav-item.active {
  background: rgba(255, 0, 0, 0.22);
  color: #fff;
}

.docs-body {
  padding: 16px 20px 24px;
  overflow: auto;
  max-height: min(70vh, 800px);
}

@media (max-width: 767px) {
  .docs-layout {
    grid-template-columns: 1fr;
  }

  .docs-nav {
    flex-direction: row;
    flex-wrap: wrap;
    border-right: none;
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
  }
}
</style>

<style>
.md-body h1,
.md-body h2,
.md-body h3 {
  margin: 1.1em 0 0.5em;
  line-height: 1.25;
  color: #fff;
}

.md-body h1 {
  font-size: 1.6rem;
  margin-top: 0;
}

.md-body h2 {
  font-size: 1.25rem;
}

.md-body h3 {
  font-size: 1.05rem;
}

.md-body p,
.md-body li {
  line-height: 1.6;
  color: rgba(255, 255, 255, 0.88);
}

.md-body ul,
.md-body ol {
  padding-left: 1.35em;
}

.md-body a {
  color: #ff6b6b;
  text-decoration: underline;
}

.md-body code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.9em;
  padding: 0.12em 0.4em;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.1);
}

.md-body pre {
  padding: 12px 14px;
  overflow: auto;
  border-radius: 10px;
  background: rgba(0, 0, 0, 0.35);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.md-body pre code {
  padding: 0;
  background: transparent;
}

.md-body table {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
  font-size: 14px;
}

.md-body th,
.md-body td {
  border: 1px solid rgba(255, 255, 255, 0.16);
  padding: 8px 10px;
  text-align: left;
}

.md-body th {
  background: rgba(255, 255, 255, 0.08);
}

.md-body blockquote {
  margin: 12px 0;
  padding: 8px 14px;
  border-left: 3px solid rgba(255, 0, 0, 0.55);
  background: rgba(255, 255, 255, 0.04);
  color: rgba(255, 255, 255, 0.75);
}
</style>
