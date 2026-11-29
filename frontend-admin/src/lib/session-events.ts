import type {Pinia} from 'pinia'
import type {Router} from 'vue-router'
import {useAuthStore} from '../stores/auth'
import {listenSession} from './session'

export function installSessionEvents(pinia: Pinia, router: Router) {
  const auth=useAuthStore(pinia)
  auth.bindRouter(router)
  return listenSession(()=>{
    if(!auth.syncToken())return
    if(!auth.token) { if(router.currentRoute.value.name!=='login')void router.replace('/login'); return }
    const path=router.currentRoute.value.name==='login'?'/':router.currentRoute.value.fullPath
    void router.replace(path)
  })
}
