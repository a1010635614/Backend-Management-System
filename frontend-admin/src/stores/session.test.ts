import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import type {App} from 'vue'
import type {Router} from 'vue-router'
import type {User,AdminRoute} from '../lib/types'

const user:User={id:1,email:'admin@example.com',role:'admin',nickname:null,bio:null,avatar_asset_id:null,
  permissions:['posts:read','posts:write','users:manage','profile:write']}
const menus:AdminRoute[]=[
  {name:'articles',path:'/articles',component:'Articles',title:'文章管理',permission:'posts:read'},
  {name:'article-edit',path:'/articles/:id/edit',component:'Editor',title:'编辑文章',permission:'posts:write',hidden:true},
  {name:'profile',path:'/profile',component:'Profile',title:'个人设置',permission:'profile:write'},
]
const post={id:42,title:'深链接文章',summary:'摘要',content:'# 内容',category:'技术',status:'draft',attachments:[]}
let router:Router, app:App|undefined, dispose:()=>void
let auth:ReturnType<(typeof import('./auth'))['useAuthStore']>
let http:(typeof import('../lib/http'))['http']
let failurePath='', failureStatus=503, network=false
let requests:string[], profile=structuredClone(user)
let override:((config:any)=>Promise<any>)|undefined

beforeEach(async()=>{
  vi.resetModules();vi.stubEnv('BASE_URL','/admin/');vi.spyOn(window,'scrollTo').mockImplementation(()=>{})
  localStorage.clear();sessionStorage.clear();window.history.replaceState({},'','/admin/')
  requests=[];failurePath='';failureStatus=503;network=false;profile=structuredClone(user);override=undefined
  localStorage.setItem('blog-token','fixture-token')
  const {createPinia,setActivePinia}=await import('pinia')
  const pinia=createPinia();setActivePinia(pinia)
  const {AxiosError}=await import('axios')
  http=(await import('../lib/http')).http
  http.defaults.adapter=async config=>{
    requests.push(config.url||'')
    if(override)return override(config)
    const response={config,status:200,statusText:'OK',headers:{},data:undefined as unknown}
    if(config.url===failurePath){
      if(network)throw new AxiosError('offline','ERR_NETWORK',config)
      throw new AxiosError('fixture failure','ERR_BAD_RESPONSE',config,undefined,{...response,status:failureStatus,
        data:{detail:failureStatus===401?'登录已失效':'会话验证暂不可用'}})
    }
    if(config.url==='/auth/me')response.data=profile
    else if(config.url==='/admin/routes')response.data=menus
    else if(config.url==='/admin/posts/42')response.data=post
    else if(config.url==='/admin/posts')response.data={items:[],total:0,page:1,pageSize:20}
    else if(config.url==='/admin/categories')response.data=[]
    else if(config.url==='/auth/email/verify')response.data={access_token:'new-token',user:profile}
    else if(config.url==='/auth/logout')response.status=204
    else throw new Error('Unexpected request: '+config.url)
    return response
  }
  router=(await import('../router')).createAdminRouter()
  auth=(await import('./auth')).useAuthStore(pinia)
  dispose=(await import('../lib/session-events')).installSessionEvents(pinia,router)
  const {createApp}=await import('vue')
  const Root=(await import('../App.vue')).default
  app=createApp(Root);app.use(pinia)
})
async function settle(){for(let i=0;i<3;i++)await (await import('vue')).nextTick();await new Promise(resolve=>setTimeout(resolve,0))}
afterEach(async()=>{dispose?.();await settle();app?.unmount();app=undefined;await settle();router?.options.history.destroy();document.body.innerHTML='';localStorage.clear();sessionStorage.clear();vi.restoreAllMocks();vi.unstubAllEnvs();vi.unstubAllGlobals()})
async function mount(){app!.use(router);const node=document.createElement('div');document.body.append(node);app!.mount(node);await router.isReady()}
function storage(key:string|null='blog-token',newValue:string|null=null){
  if(key===null)localStorage.clear()
  else if(newValue===null)localStorage.removeItem(key)
  else localStorage.setItem(key,newValue)
  window.dispatchEvent(new StorageEvent('storage',{key,newValue,storageArea:localStorage}))
}

describe('持久会话、实际页面和异常边界',{timeout:20_000},()=>{
  it('全新Pinia/Router从localStorage恢复深链接并渲染真实编辑器',async()=>{
    await router.push('/articles/42/edit');await mount()
    await vi.waitFor(()=>expect(document.querySelector('input')?.value).toBe('深链接文章'))
    expect(document.body.textContent).toContain('继续这篇故事')
    expect(router.currentRoute.value.name).toBe('article-edit')
    expect(auth.token).toBe('fixture-token')
    expect(requests.filter(path=>path==='/auth/me')).toHaveLength(1)
    expect(requests.filter(path=>path==='/admin/routes')).toHaveLength(1)
  })
  it('并发恢复共用进行中的工作，只请求一组用户和菜单',async()=>{
    await Promise.all([auth.bootstrap(),auth.bootstrap(),auth.bootstrap()])
    expect(requests).toEqual(['/auth/me','/admin/routes'])
  })
  it.each(['blog-token',null])('storage清除(%s)同步清理身份、动态路由并跳转登录',async key=>{
    await router.push('/articles/42/edit');await mount()
    await vi.waitFor(()=>expect(document.querySelector('textarea')).not.toBeNull())
    const textarea=document.querySelector('textarea')!;textarea.value='未保存的修改';textarea.dispatchEvent(new Event('input',{bubbles:true}))
    await settle()
    storage(key)
    await vi.waitFor(()=>expect(router.currentRoute.value.name).toBe('login'))
    expect(auth.user).toBeNull();expect(auth.routes).toEqual([]);expect(router.hasRoute('profile')).toBe(false)
    expect(localStorage.getItem('blog-token')).toBeNull()
  })
  it.each(['/auth/me','/admin/routes'])('%s返回503保留凭据，显示可重试状态',async path=>{
    failurePath=path
    await router.push('/articles/42/edit');await mount()
    expect(router.currentRoute.value.name).toBe('session-unavailable')
    expect(localStorage.getItem('blog-token')).toBe('fixture-token')
    expect(auth.token).toBe('fixture-token');expect(document.body.textContent).toContain('会话验证暂不可用')
    failurePath='';await router.push('/articles/42/edit')
    expect(router.currentRoute.value.name).toBe('article-edit')
  })
  it('网络错误保留凭据，不跳转登录',async()=>{
    failurePath='/auth/me';network=true
    await router.push('/articles')
    expect(router.currentRoute.value.name).toBe('session-unavailable')
    expect(auth.error).toContain('网络连接失败');expect(localStorage.getItem('blog-token')).toBe('fixture-token')
  })
  it('明确认证401清理当前会话并跳转登录',async()=>{
    failurePath='/auth/me';failureStatus=401
    await router.push('/articles')
    expect(router.currentRoute.value.name).toBe('login');expect(auth.token).toBe('')
    expect(localStorage.getItem('blog-token')).toBeNull()
  })
  it('验证码401不清理已有会话，退出503也不伪装成功',async()=>{
    await auth.bootstrap()
    failurePath='/auth/email/verify';failureStatus=401
    await expect(auth.login('admin@example.com','000000')).rejects.toThrow()
    expect(auth.user?.id).toBe(1);expect(localStorage.getItem('blog-token')).toBe('fixture-token')
    failurePath='/auth/logout';failureStatus=503
    await expect(auth.logout()).rejects.toThrow()
    expect(auth.user?.id).toBe(1);expect(localStorage.getItem('blog-token')).toBe('fixture-token')
  })
  it('其他标签更换token后不保留旧用户和菜单',async()=>{
    await router.push('/articles')
    profile={...user,id:2,email:'second@example.com',role:'editor'}
    storage('blog-token','second-token')
    await vi.waitFor(()=>expect(auth.user?.id).toBe(2))
    expect(auth.token).toBe('second-token');expect(localStorage.getItem('blog-token')).toBe('second-token')
  })
  it('旧会话迟到的401不能删除新token',async()=>{
    await auth.bootstrap()
    let rejectOld!:(reason:unknown)=>void
    override=config=>new Promise((_resolve,reject)=>{rejectOld=()=>import('axios').then(({AxiosError})=>reject(new AxiosError('expired','ERR_BAD_REQUEST',config,undefined,{config,status:401,statusText:'Unauthorized',headers:{'x-session-invalid':'1'},data:{detail:'登录已失效'}})))})
    const old=http.get('/admin/posts').catch(()=>{})
    await vi.waitFor(()=>expect(rejectOld).toBeDefined())
    override=undefined
    await auth.login('admin@example.com','123456')
    rejectOld(null);await old
    expect(localStorage.getItem('blog-token')).toBe('new-token');expect(auth.token).toBe('new-token')
  })
  it('退出后迟到的恢复结果不能复活用户或路由',async()=>{
    let resolve!:(value:unknown)=>void
    override=config=>new Promise(done=>{resolve=data=>done({config,status:200,statusText:'OK',headers:{},data})})
    const old=auth.bootstrap().catch(()=>{})
    await vi.waitFor(()=>expect(resolve).toBeDefined())
    storage();resolve(user);await old
    expect(auth.user).toBeNull();expect(auth.routes).toEqual([]);expect(auth.token).toBe('')
  })
  it('头像完成上传但未保存时使用本地预览，保存和清空后同步顶栏',async()=>{
    const identifier='f7b273ca-25f4-47bf-b1b7-010781746c61'
    const updates:Record<string,unknown>[]=[]
    const NativeURL=URL, revoke=vi.fn()
    vi.stubGlobal('URL',class extends NativeURL{static createObjectURL=vi.fn(()=> 'blob:avatar-fixture');static revokeObjectURL=revoke})
    const axios=(await import('axios')).default
    const put=vi.spyOn(axios,'put').mockResolvedValue({data:{}})
    override=async config=>{
      let data:unknown
      if(config.url==='/auth/me')data=profile
      else if(config.url==='/admin/routes')data=menus
      else if(config.url==='/uploads/presign')data={id:identifier,uploadUrl:'https://storage.example.com/avatar'}
      else if(config.url===`/uploads/${identifier}/complete`)data={id:identifier,filename:'avatar.png',contentType:'image/png',size:12,url:`/api/media/${identifier}`}
      else if(config.url==='/auth/me/profile'){
        const body=JSON.parse(config.data);updates.push(body)
        profile={...profile,...body,nickname:body.nickname.trim()||null,bio:body.bio.trim()||null};data=profile
      }else throw new Error('Unexpected profile request '+config.url)
      return {config,status:200,statusText:'OK',headers:{},data}
    }
    await router.push('/profile');await mount();await settle()
    const name=document.querySelector('input')!;name.value='  个性昵称  ';name.dispatchEvent(new Event('input',{bubbles:true}))
    const bio=document.querySelector('textarea')!;bio.value='  简介  ';bio.dispatchEvent(new Event('input',{bubbles:true}))
    await settle()
    const file=document.querySelector('input[type="file"]')!
    Object.defineProperty(file,'files',{value:[new File(['avatar-bytes'],'avatar.png',{type:'image/png'})]})
    file.dispatchEvent(new Event('change',{bubbles:true}))
    await vi.waitFor(()=>expect(document.querySelector('img[alt="头像预览"]')?.getAttribute('src')).toBe('blob:avatar-fixture'))
    expect(updates).toEqual([]);expect(auth.user?.avatar_asset_id).toBeNull()
    expect(put.mock.calls[0]![2]?.headers).toEqual({'Content-Type':'image/png'})
    document.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
    await vi.waitFor(()=>expect(auth.displayName).toBe('个性昵称'))
    expect(auth.user?.avatar_asset_id).toBe(identifier);expect(revoke).toHaveBeenCalledWith('blob:avatar-fixture')
    await settle();expect(document.querySelector('.admin-account')?.textContent).toContain('个性昵称')
    const clear=[...document.querySelectorAll('button')].find(button=>button.textContent?.includes('清空头像'))!
    clear.click();await settle()
    expect(auth.user?.avatar_asset_id).toBe(identifier)
    document.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
    await vi.waitFor(()=>expect(auth.user?.avatar_asset_id).toBeNull())
    expect(updates[1]?.avatar_asset_id).toBeNull()
  })
})
