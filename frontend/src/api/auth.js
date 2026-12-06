import http from '../utils/http'

export function login(username, password) {
  return http.post('/auth/login', { username, password })
}

export function me() {
  return http.get('/auth/me')
}

/** @param {FormData} formData */
export function updateMe(formData) {
  return http.put('/auth/me', formData)
}

export function regeneratePublishKey() {
  return http.post('/auth/me/publish-key')
}

export function logout() {
  return http.post('/auth/logout')
}
