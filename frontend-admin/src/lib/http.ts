import axios from 'axios'
import { invalidateToken, readToken } from './session'

export const http = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || '/api', timeout: 15000 })
http.interceptors.request.use(config => {
  const token = readToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  else config.headers.delete('Authorization')
  return config
})
http.interceptors.response.use(response => response, error => {
  if (axios.isAxiosError(error) && error.response?.status === 401) {
    const path = error.config?.url?.split('?')[0] || ''
    const loginRequest = /\/auth\/(?:email\/(?:send|verify)|config)$/.test(path)
    const authorization = error.config?.headers?.Authorization
    const detail: unknown = error.response.data?.detail
    const invalidSession = error.response.headers['x-session-invalid'] === '1' ||
      (typeof detail === 'string' && ['登录已失效', '登录已退出', '账号不可用', '请先登录'].includes(detail))
    if (!loginRequest && invalidSession && typeof authorization === 'string' && authorization.startsWith('Bearer ')) {
      invalidateToken(authorization.slice(7))
    }
  }
  return Promise.reject(error)
})
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail: unknown = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    return error.response ? `请求失败（${error.response.status}）` : '网络连接失败，请稍后重试'
  }
  return error instanceof Error ? error.message : '操作失败，请重试'
}
