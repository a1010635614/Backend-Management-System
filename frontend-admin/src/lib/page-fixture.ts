// Shared real Vue/Pinia/Router fixture; HTTP is mocked only at the Axios adapter.
import {createApp,h,nextTick} from 'vue'
import type {Component,App} from 'vue'
import {createPinia,setActivePinia} from 'pinia'
import {createMemoryHistory,createRouter,RouterView} from 'vue-router'
import type {Router} from 'vue-router'
import {ElMessageBox} from 'element-plus'
import {http} from './http'
import {useAuthStore} from '../stores/auth'
import type {User} from './types'
export const fixtureUser:User={id:1,email:'admin@example.com',role:'admin',nickname:null,bio:null,avatar_asset_id:null,permissions:['assets:read','assets:delete','analytics:read','posts:read','posts:write','posts:delete','categories:read','categories:manage','site:manage','comments:moderate']}
export async function settlePage(){for(let i=0;i<4;i++)await nextTick();await new Promise(resolve=>setTimeout(resolve,0))}
export async function mountPage(component:Component,handler:(config:any)=>unknown|Promise<unknown>,path='/articles/42/edit',prepare?:()=>void,user:User=fixtureUser){
  localStorage.clear();localStorage.setItem('blog-token','fixture-token')
  prepare?.()
  const pinia=createPinia();setActivePinia(pinia);const auth=useAuthStore(pinia);auth.user={...user};auth.ready=true
  http.defaults.adapter=async config=>({data:await handler(config),config,status:200,statusText:'OK',headers:{}})
  const router=createRouter({history:createMemoryHistory(),routes:[{path:'/',redirect:'/page'},{path:'/articles/:id/edit',component},{path:'/articles/new',component},{path:'/page',component},{path:'/login',component:{template:'<p>登录</p>'}}]})
  const app=createApp({render:()=>h(RouterView)});app.use(pinia);app.use(router);await router.push(path)
  const node=document.createElement('div');document.body.append(node);app.mount(node);await router.isReady();await settlePage()
  return {app,router,auth,async dispose(){await settlePage();app.unmount();ElMessageBox.close();await settlePage();router.options.history.destroy();document.body.innerHTML='';localStorage.clear()}}
}
export function inputValue(label:string,value:string){const input=document.querySelector(`[aria-label="${label}"]`) as HTMLInputElement|HTMLTextAreaElement;if(!input)throw new Error('Missing input '+label);input.value=value;input.dispatchEvent(new Event('input',{bubbles:true}));return input}
export function clickText(text:string){const button=[...document.querySelectorAll('button')].find(node=>node.textContent?.trim()===text);if(!button)throw new Error('Missing button '+text);button.click();return button}
