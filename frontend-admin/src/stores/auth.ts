import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import type { Router } from 'vue-router'
import { http, errorMessage } from '../lib/http'
import { clearLegacyToken, readToken, writeToken } from '../lib/session'
import type { AdminRoute, AuthResult, ProfileInput, User } from '../lib/types'

export const useAuthStore = defineStore('auth', () => {
  clearLegacyToken()
  const token = ref(readToken())
  const user = ref<User | null>(null), routes = ref<AdminRoute[]>([]), ready = ref(false), error = ref('')
  let pending: Promise<void> | null = null, generation = 0
  let activeRouter: Router | null = null
  const can = computed(() => (permission: string) => user.value?.permissions.includes(permission) || false)
  const displayName = computed(() => user.value?.nickname || user.value?.email.split('@')[0] || '')
  function bindRouter(router: Router) { activeRouter = router }
  function clearMemory(next = '') {
    generation++
    for(const route of routes.value) activeRouter?.removeRoute(route.name)
    token.value=next; user.value=null; routes.value=[]; ready.value=false; pending=null; error.value=''
  }
  function reset() { writeToken(''); clearMemory() }
  function syncToken() { const next=readToken(); if(next===token.value)return false; clearMemory(next); return true }
  function assertSession(expected:string, version:number) {
    if(version!==generation || token.value!==expected || readToken()!==expected)throw new Error('会话已变化，请重试')
  }
  async function bootstrap() {
    syncToken()
    if(!token.value || ready.value) return
    if(pending) return pending
    const expected=token.value, version=generation
    const task = (async () => {
      const response = await http.get<User>('/auth/me')
      assertSession(expected,version)
      const menu = await http.get<AdminRoute[]>('/admin/routes')
      assertSession(expected,version)
      user.value=response.data; routes.value=menu.data; ready.value=true; error.value=''
    })()
    pending=task
    try { await task }
    catch(failure) { if(generation===version && readToken()===expected)error.value=errorMessage(failure); throw failure }
    finally { if(pending===task)pending=null }
  }
  async function login(email:string, code:string) {
    const version=generation, expected=readToken()
    const {data} = await http.post<AuthResult>('/auth/email/verify',{email,code})
    if(generation!==version || readToken()!==expected)throw new Error('会话已变化，请重新登录')
    writeToken(data.access_token); clearMemory(data.access_token); user.value=data.user
  }
  async function logout() { const expected=token.value; await http.post('/auth/logout'); if(readToken()===expected)reset() }
  async function saveProfile(input:ProfileInput) {
    const expected=token.value, version=generation
    const {data}=await http.patch<User>('/auth/me/profile',input)
    assertSession(expected,version); user.value=data; return data
  }
  return {token,user,routes,ready,error,displayName,can,bindRouter,reset,syncToken,bootstrap,login,logout,saveProfile}
})
