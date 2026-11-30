import {createApp,nextTick} from 'vue'
import {createPinia,setActivePinia} from 'pinia'
import {createMemoryHistory} from 'vue-router'
import {AxiosError} from 'axios'
import App from '../App.vue'
import {http} from '../lib/http'
import {createWebRouter,installWebNavigation} from '../router'
import {installSessionEvents} from '../lib/session-events'
import {useSiteStore} from '../stores/site'
export const asset='f7b273ca-25f4-47bf-b1b7-010781746c61'
export const site={site_title:'测试纸间',site_subtitle:'慢慢阅读',announcement:null,icp_number:'测试备案号',footer_links:[{name:'示例','url':'https://example.com'}],about_markdown:null}
export const post={id:42,title:'测试文章',summary:'摘要内容',category:'技术',category_slug:'tech',category_id:1,cover_asset_id:null,reading_time_minutes:3,readMinutes:3,status:'published',views:7,likes:0,createdAt:'2026-01-01T00:00:00Z',updatedAt:'2026-01-01T00:00:00Z',content:'## 中文标题\n\n正文\n\n### 小节\n\n```py\nprint("hello")\n```',attachments:[],author:{nickname:'作者昵称',avatar_asset_id:null,bio:'作者简介'},prev_post:{id:43,title:'较新文章'},next_post:{id:41,title:'较旧文章'}}
export function responseError(config:any,status:number,detail='fixture failure'):never{throw new AxiosError(detail,'ERR_BAD_RESPONSE',config,undefined,{config,status,statusText:'fixture',headers:{},data:{detail}})}
export function defaultResponse(config:any):unknown{
  if(config.url==='/tags')return [{id:1,name:'中文标签',slug:'tag-1',count:1}]
  if(/\/comments$/.test(config.url))return {items:[],total:0,comment_total:0,page:1,pageSize:20}
  if(config.url==='/site/config')return site
  if(config.url==='/categories')return [{id:1,name:'技术',slug:'tech',sort_order:0,count:1}]
  if(config.url==='/posts')return {items:[post],total:1,page:1,pageSize:9}
  if(config.url==='/posts/archive')return [{id:42,title:post.title,category:'技术',category_slug:'tech',created_at:post.createdAt}]
  if(/^\/posts\/\d+\/view$/.test(config.url))return {}
  if(/^\/posts\/\d+$/.test(config.url))return {...post,id:Number(config.url.split('/').at(-1))}
  throw new Error('Unexpected request '+config.url)
}
export async function settle(){for(let i=0;i<4;i++)await nextTick();await new Promise(resolve=>setTimeout(resolve,0))}
export async function mountRoute(path:string,handler:(config:any)=>unknown|Promise<unknown>=defaultResponse,prepare?:()=>void){
  localStorage.clear();sessionStorage.clear();localStorage.setItem('analytics-consent','no');prepare?.()
  const pinia=createPinia();setActivePinia(pinia)
  const requests:any[]=[]
  http.defaults.adapter=async config=>{requests.push(config);return {config,status:200,statusText:'OK',headers:{},data:await handler(config)}}
  const router=createWebRouter(createMemoryHistory()),app=createApp(App)
  app.use(pinia);const session=installSessionEvents(pinia,router),navigation=installWebNavigation(router,pinia)
  await router.push(path);app.use(router)
  const node=document.createElement('div');document.body.append(node);app.mount(node);await router.isReady();await settle()
  return {app,router,pinia,site:useSiteStore(pinia),requests,async dispose(){await settle();app.unmount();session();navigation();router.options.history.destroy();await settle();document.body.innerHTML='';localStorage.clear();sessionStorage.clear()}}
}
