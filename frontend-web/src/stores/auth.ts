import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { http, errorMessage } from '../lib/http'
import { clearLegacyToken, readToken, writeToken } from '../lib/session'
import type { AuthResult, User } from '../lib/types'

export const useAuthStore = defineStore('auth', () => {
  clearLegacyToken()
  const token = ref(readToken())
  const user = ref<User | null>(null), error = ref('')
  let pending: Promise<void> | null=null, generation=0
  const authenticated = computed(() => !!token.value && !!user.value)
  function clearMemory(next='') { generation++; token.value=next; user.value=null; error.value=''; pending=null }
  function reset() { writeToken(''); clearMemory() }
  function syncToken() { const next=readToken(); if(next===token.value)return false; clearMemory(next); return true }
  async function refresh() {
    syncToken()
    if (!token.value) return
    if(pending)return pending
    const expected=token.value, version=generation
    const task=(async()=>{
      const {data}=await http.get<User>('/auth/me')
      if(generation===version && readToken()===expected) { user.value=data; error.value='' }
    })()
    pending=task
    try { await task }
    catch(failure) { if(generation===version && readToken()===expected)error.value=errorMessage(failure); throw failure }
    finally { if(pending===task)pending=null }
  }
  async function login(email: string, code: string) {
    const version=generation, expected=readToken()
    const { data } = await http.post<AuthResult>('/auth/email/verify', { email, code })
    if(generation!==version || readToken()!==expected)throw new Error('会话已变化，请重新登录')
    writeToken(data.access_token); clearMemory(data.access_token); user.value=data.user
  }
  async function logout() { const expected=token.value; await http.post('/auth/logout'); if(readToken()===expected)reset() }
  return { token, user, error, authenticated, reset, syncToken, refresh, login, logout }
})
