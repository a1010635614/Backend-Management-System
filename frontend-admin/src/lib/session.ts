export const TOKEN_KEY = 'blog-token'

export function readToken(): string {
  try { return localStorage.getItem(TOKEN_KEY) || '' } catch { return '' }
}
export function writeToken(token: string) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch { throw new Error('浏览器无法保存登录状态，请检查站点存储设置') }
}
export function clearLegacyToken() {
  try { sessionStorage.removeItem(TOKEN_KEY) } catch { /* Never restore a legacy token. */ }
}
export function invalidateToken(expected: string) {
  if (!expected || readToken() !== expected) return
  writeToken('')
  window.dispatchEvent(new Event('blog:unauthorized'))
}
export function listenSession(change: () => void): () => void {
  const storage = (event: StorageEvent) => {
    if (event.storageArea === localStorage && (event.key === TOKEN_KEY || event.key === null)) change()
  }
  window.addEventListener('storage', storage)
  window.addEventListener('blog:unauthorized', change)
  return () => {
    window.removeEventListener('storage', storage)
    window.removeEventListener('blog:unauthorized', change)
  }
}
export function safeRedirect(value: unknown): string {
  return typeof value === 'string' && value.startsWith('/') && !value.startsWith('//') && !value.includes('\\') ? value : '/'
}
