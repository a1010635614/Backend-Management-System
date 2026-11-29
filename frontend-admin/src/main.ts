import {createApp} from 'vue'
import {createPinia} from 'pinia'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import App from './App.vue'
import {router} from './router'
import {installSessionEvents} from './lib/session-events'
import './style.css'

const app=createApp(App), pinia=createPinia()
app.use(pinia)
installSessionEvents(pinia,router)
app.use(router)
app.mount('#app')
