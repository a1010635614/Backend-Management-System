import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import {createWebRouter,installWebNavigation} from './router'
import { useAuthStore } from './stores/auth'
import { installSessionEvents } from './lib/session-events'
import './style.css'

const router = createWebRouter()
const app = createApp(App), pinia = createPinia()
app.use(pinia)
installSessionEvents(pinia,router)
installWebNavigation(router,pinia)
app.use(router)
const auth = useAuthStore(pinia)
app.mount('#app')
void auth.refresh().catch(()=>{})
