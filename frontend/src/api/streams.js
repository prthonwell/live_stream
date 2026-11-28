import http from '../utils/http'

export function listStreams(q = '') {
  return http.get('/streams', { params: { q: q || undefined } })
}

export function listMediaPaths() {
  return http.get('/streams/media-paths')
}

export function createStream(payload = {}) {
  return http.post('/streams', payload)
}

export function getStream(id) {
  return http.get(`/streams/${id}`)
}

export function updateStream(id, payload) {
  return http.put(`/streams/${id}`, payload)
}

export function deleteStream(id) {
  return http.delete(`/streams/${id}`)
}

export function playStream(id, playPassword) {
  return http.post(`/streams/${id}/play`, { playPassword })
}

export function refreshPlay(id, playSessionToken) {
  return http.post(`/streams/${id}/play/refresh`, { playSessionToken })
}
