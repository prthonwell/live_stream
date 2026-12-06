import http from '../utils/http'

export function listUsers(q = '') {
  return http.get('/users', { params: { q: q || undefined } })
}

export function createUser(payload) {
  return http.post('/users', payload)
}

export function updateUser(id, payload) {
  return http.put(`/users/${id}`, payload)
}

export function deleteUser(id) {
  return http.delete(`/users/${id}`)
}

export function regenerateUserPublishKey(id) {
  return http.post(`/users/${id}/publish-key`)
}
