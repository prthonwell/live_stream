import http from '../utils/http'

export function login(username, password) {
  return http.post('/auth/login', { username, password })
}

export function me() {
  return http.get('/auth/me')
}

export function updateMe(payload) {
  return http.put('/auth/me', payload)
}

export function logout() {
  return http.post('/auth/logout')
}
