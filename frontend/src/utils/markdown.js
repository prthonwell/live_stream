// Markdown 渲染与 XSS 净化（使用文档）。
import MarkdownIt from 'markdown-it'
import DOMPurify from 'dompurify'

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
})

export function renderMarkdown(source) {
  const raw = md.render(source || '')
  return DOMPurify.sanitize(raw)
}
