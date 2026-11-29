import type {Pinia} from 'pinia'
import type {Router} from 'vue-router'
import {useAuthStore} from '../stores/auth'
import {listenSession} from './session'

export function installSessionEvents(pinia: Pinia, router: Router) {
  const auth=useAuthStore(pinia)
  return listenSession(()=>{
    if(!auth.syncToken())return
    if(!auth.token) { void router.replace('/login'); return }
    void auth.refresh().catch(()=>{})
  })
}
