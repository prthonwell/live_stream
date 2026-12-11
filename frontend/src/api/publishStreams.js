// 推流表 API 客户端。
import http from '../utils/http'

export function listPublishStreams(q = '', status) {
  return http.get('/publish-streams', {
    params: { q: q || undefined, status: status || undefined },
  })
}

export function listResolutions() {
  return http.get('/publish-streams/meta/resolutions')
}

export function listBitrates() {
  return http.get('/publish-streams/meta/bitrates')
}

export function createPublishStream(payload) {
  return http.post('/publish-streams', payload)
}

export function getPublishStream(id) {
  return http.get(`/publish-streams/${id}`)
}

export function updatePublishStream(id, payload) {
  return http.put(`/publish-streams/${id}`, payload)
}

export function deletePublishStream(id) {
  return http.delete(`/publish-streams/${id}`)
}

export function regeneratePublishStreamKey(id) {
  return http.post(`/publish-streams/${id}/publish-key`)
}

export function disablePublishStream(id) {
  return http.post(`/publish-streams/${id}/disable`)
}

export function enablePublishStream(id) {
  return http.post(`/publish-streams/${id}/enable`)
}
