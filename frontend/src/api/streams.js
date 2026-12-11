// 房间/播放/MediaMTX 相关 API 客户端。
import http from '../utils/http'

export function listStreams(q = '') {
  return http.get('/streams', { params: { q: q || undefined } })
}

export function listMediaPaths() {
  return http.get('/streams/media-paths')
}

export function listRtmpConns() {
  return http.get('/streams/rtmp-conns')
}

export function kickRtmpConn(id) {
  return http.post(`/streams/rtmp-conns/${encodeURIComponent(id)}/kick`)
}

export function kickMediaPath(name) {
  return http.post('/streams/media-paths/kick', null, { params: { name } })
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

export function heartbeat(id, playSessionToken) {
  return http.post(`/streams/${id}/heartbeat`, { playSessionToken })
}

export function listViewers(id) {
  return http.get(`/streams/${id}/viewers`)
}

export function listChat(id, playSessionToken, afterId) {
  return http.get(`/streams/${id}/chat`, {
    params: {
      playSessionToken,
      afterId: afterId || undefined,
    },
  })
}

export function sendChat(id, playSessionToken, text) {
  return http.post(`/streams/${id}/chat`, { playSessionToken, text })
}
