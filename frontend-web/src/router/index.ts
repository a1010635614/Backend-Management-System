import {createRouter,createWebHistory} from 'vue-router'
import type {Router,RouterHistory} from 'vue-router'
import type {Pinia} from 'pinia'
import {enableAnalytics,track} from '../lib/analytics'
import {installPageTitles} from '../lib/page-title'
export function createWebRouter(history:RouterHistory=createWebHistory(import.meta.env.BASE_URL)){
  return createRouter({history,routes:[
    {path:'/',name:'home',component:()=>import('../views/Home.vue'),meta:{title:'日常与远方'}},
    {path:'/posts/:id',name:'post',component:()=>import('../views/Detail.vue'),meta:{title:'阅读文章'}},
    {path:'/archive',name:'archive',component:()=>import('../views/Archive.vue'),meta:{title:'归档'}},
    {path:'/about',name:'about',component:()=>import('../views/About.vue'),meta:{title:'关于'}},
    {path:'/login',name:'login',component:()=>import('../views/Login.vue'),meta:{title:'邮箱登录'}},
    {path:'/:pathMatch(.*)*',name:'not-found',component:()=>import('../views/NotFound.vue'),meta:{title:'页面未找到'}},
  ],scrollBehavior(to,from,saved){
    // Markdown headings are created after the asynchronous article request.
    // MarkdownBody handles their initial hash once its DOM is ready.
    if(to.hash&&['post','about'].includes(String(to.name)))return false
    return saved||(to.hash?{el:to.hash,behavior:'smooth'}:{top:0})
  }})
}
export function installWebNavigation(router:Router,pinia:Pinia){
  const titles=installPageTitles(router,pinia)
  const remove=router.afterEach((to,from,failure)=>{
    if(failure)return
    // Heading-only navigation is not another pageview; actual SPA page/query
    // navigation (including a return visit) keeps the existing consent pipeline.
    if(to.path===from.path&&JSON.stringify(to.query)===JSON.stringify(from.query)&&to.hash!==from.hash)return
    track(to.path)
  })
  void router.isReady().then(()=>{try{if(localStorage.getItem('analytics-consent')==='yes')void enableAnalytics()}catch{/* Consent storage is optional. */}})
  return ()=>{remove();titles()}
}
