import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'

let auth:ReturnType<(typeof import('./auth'))['useAuthStore']>
let http:(typeof import('../lib/http'))['http'], calls:number, status:number
let dispose:()=>void
let router:import('vue-router').Router
beforeEach(async()=>{
  vi.resetModules();localStorage.clear();sessionStorage.clear();calls=0;status=200
  localStorage.setItem('blog-token','fixture-token')
  const {createPinia,setActivePinia}=await import('pinia');const pinia=createPinia();setActivePinia(pinia)
  const {AxiosError}=await import('axios');http=(await import('../lib/http')).http
  http.defaults.adapter=async config=>{
    calls++
    const result={config,status,statusText:'fixture',headers:{},data:{id:1,email:'test@example.com',role:'viewer',permissions:[],nickname:null,avatar_asset_id:null,bio:null}}
    if(status!==200)throw new AxiosError('fixture','ERR_BAD_RESPONSE',config,undefined,{...result,data:{detail:status===401?'登录已失效':'服务暂不可用'}})
    return result
  }
  auth=(await import('./auth')).useAuthStore(pinia)
  const {createRouter,createMemoryHistory}=await import('vue-router')
  router=createRouter({history:createMemoryHistory(),routes:[{path:'/',component:{template:'<p>home</p>'}},{path:'/login',component:{template:'<p>login</p>'}}]})
  await router.push('/')
  dispose=(await import('../lib/session-events')).installSessionEvents(pinia,router)
})
afterEach(()=>{dispose?.();router?.options.history.destroy();localStorage.clear();vi.restoreAllMocks()})
describe('前台持久会话',()=>{
  it('新store从localStorage恢复，合并并发请求',async()=>{
    await Promise.all([auth.refresh(),auth.refresh(),auth.refresh()])
    expect(auth.authenticated).toBe(true);expect(calls).toBe(1)
  })
  it('503保留token与已有用户，只报告异常',async()=>{
    await auth.refresh();status=503
    await expect(auth.refresh()).rejects.toThrow()
    expect(auth.authenticated).toBe(true);expect(auth.error).toBe('服务暂不可用')
    expect(localStorage.getItem('blog-token')).toBe('fixture-token')
  })
  it('认证401清理会话并进入登录',async()=>{
    status=401;await expect(auth.refresh()).rejects.toThrow()
    await vi.waitFor(()=>expect(router.currentRoute.value.path).toBe('/login'))
    expect(auth.token).toBe('');expect(localStorage.getItem('blog-token')).toBeNull()
  })
  it('其他标签页清空localStorage同步退出',async()=>{
    await auth.refresh();localStorage.clear()
    window.dispatchEvent(new StorageEvent('storage',{key:null,storageArea:localStorage}))
    await vi.waitFor(()=>expect(router.currentRoute.value.path).toBe('/login'))
    expect(auth.authenticated).toBe(false);expect(auth.user).toBeNull()
  })
})
