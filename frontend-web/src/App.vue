<script setup lang="ts">
import {BookOpen,PenLine,UserRound,Menu} from '@lucide/vue'
import {computed,onMounted,ref,watch} from 'vue'
import {useRoute} from 'vue-router'
import {useAuthStore} from './stores/auth'
import {useSiteStore} from './stores/site'
import {errorMessage} from './lib/http'
import AnalyticsConsent from './components/AnalyticsConsent.vue'
const auth=useAuthStore(),site=useSiteStore(),route=useRoute(),error=ref(''),menu=ref(false),dismissed=ref('')
try{dismissed.value=sessionStorage.getItem('blog-announcement-dismissed')||''}catch{/* In-memory dismissal still works. */}
const announcement=computed(()=>site.config.announcement&&site.config.announcement!==dismissed.value?site.config.announcement:'')
const adminUrl=import.meta.env.VITE_ADMIN_URL||(import.meta.env.DEV?'http://127.0.0.1:5174/admin/':'/admin/')
function dismiss(){dismissed.value=site.config.announcement||'';try{sessionStorage.setItem('blog-announcement-dismissed',dismissed.value)}catch{/* Optional session storage. */}}
async function logout(){try{await auth.logout()}catch(failure){error.value=errorMessage(failure)}}
watch(()=>route.fullPath,()=>menu.value=false)
onMounted(()=>void site.load())
</script>
<template><a class="skip-link" href="#main">跳到正文</a><div class="shell"><div v-if="announcement" class="announcement" role="region" aria-label="站点公告"><span>{{announcement}}</span><button aria-label="关闭公告" @click="dismiss">×</button></div><header class="topbar" @keydown.esc="menu=false"><RouterLink class="brand" to="/" :aria-label="site.config.site_title+'首页'"><span class="brand-icon"><BookOpen :size="19"/></span><span class="brand-copy"><span>{{site.config.site_title}}</span><small>{{site.config.site_subtitle}}</small></span></RouterLink><button class="menu-toggle" aria-label="切换导航菜单" aria-controls="main-navigation" :aria-expanded="menu" @click="menu=!menu"><Menu :size="22"/></button><nav id="main-navigation" class="header-navigation" :class="{'is-open':menu}" aria-label="主导航"><RouterLink to="/">首页</RouterLink><RouterLink to="/archive">归档</RouterLink><RouterLink to="/about">关于</RouterLink></nav><div class="actions"><a class="button write-link" :href="adminUrl"><PenLine :size="15"/><span>管理后台</span></a><button v-if="auth.authenticated" class="avatar" aria-label="退出登录" @click="logout"><UserRound :size="18"/></button><RouterLink v-else class="avatar" to="/login" aria-label="邮箱登录"><UserRound :size="18"/></RouterLink></div></header><p v-if="error||auth.error" class="error" role="alert">{{error||auth.error}}</p><main id="main"><RouterView/></main><footer class="site-footer"><div><span>© {{new Date().getFullYear()}} {{site.config.site_title}}</span><p v-if="site.config.icp_number" class="footer-icp"><a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">{{site.config.icp_number}}</a></p></div><div class="footer-right"><a href="/api/rss.xml" rel="noopener noreferrer" type="application/rss+xml">RSS 订阅</a><span>{{site.config.site_subtitle}}</span><nav v-if="site.config.footer_links.length" aria-label="页脚链接"><a v-for="(link,index) in site.config.footer_links" :key="index" :href="link.url" target="_blank" rel="noopener noreferrer">{{link.name}}</a></nav></div></footer></div><AnalyticsConsent/></template>
