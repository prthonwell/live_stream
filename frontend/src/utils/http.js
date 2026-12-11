// Axios 封装：Bearer、统一错误与 401 跳转。
import axios from 'axios'
import { useUserStore } from '../stores/user'
import router from '../router'

const http = axios.create({
  baseURL: '/api',
  timeout: 20000,
})

http.interceptors.request.use((config) => {
  const user = useUserStore()
  if (user.accessToken) {
    config.headers.Authorization = `Bearer ${user.accessToken}`
  }
  return config
})

http.interceptors.response.use(
  (resp) => {
    const body = resp.data
    if (body && typeof body.code === 'number' && body.code !== 0) {
      const err = new Error(body.message || '请求失败')
      err.code = body.code
      err.response = resp
      return Promise.reject(err)
    }
    return body
  },
  (error) => {
    const status = error.response?.status
    const code = error.response?.data?.code
    if (status === 401 && code !== 40301) {
      const user = useUserStore()
      user.clear()
      if (router.currentRoute.value.path !== '/login') {
        router.push({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
      }
    }
    const msg = error.response?.data?.message || error.message
    const err = new Error(msg)
    err.code = code
    return Promise.reject(err)
  },
)

export default http
