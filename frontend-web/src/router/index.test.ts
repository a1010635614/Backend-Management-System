import {afterEach,beforeEach,expect,it,vi} from 'vitest'
let router:import('vue-router').Router,dispose:()=>void
let http:(typeof import('../lib/http'))['http'],pinia:import('pinia').Pinia
let events:any[]=[]
beforeEach(async()=>{
  vi.resetModules();localStorage.clear();sessionStorage.clear();delete window._hmt;document.querySelector('#baidu-analytics')?.remove();events=[]
  vi.spyOn(window,'scrollTo').mockImplementation(()=>{})
  const {createPinia,setActivePinia}=await import('pinia');pinia=createPinia();setActivePinia(pinia)
  http=(await import('../lib/http')).http
  http.defaults.adapter=async config=>{if(config.url==='/analytics/events')events.push(JSON.parse(config.data));return {config,status:200,statusText:'OK',headers:{},data:config.url==='/public/config'?{baiduId:'a'.repeat(32)}:{}}}
  const {createMemoryHistory}=await import('vue-router'),routes=await import('./index');router=routes.createWebRouter(createMemoryHistory())
})
afterEach(()=>{dispose?.();router?.options.history.destroy();localStorage.clear();sessionStorage.clear();vi.restoreAllMocks()})
it('归档/关于/404路由可直接匹配，未同意统计时不发送事件或加载百度',async()=>{
  dispose=(await import('./index')).installWebNavigation(router,pinia)
  for(const [path,name] of [['/archive','archive'],['/about','about'],['/unknown/deep-link','not-found']]){await router.push(path!);expect(router.currentRoute.value.name).toBe(name)}
  expect(events).toEqual([]);expect(localStorage.getItem('blog-visitor')).toBeNull();expect(document.querySelector('#baidu-analytics')).toBeNull()
})
it('恢复统计同意后初始深链接和SPA往返都上报，hash目录不新增PV且查询不泄露',async()=>{
  localStorage.setItem('analytics-consent','yes');dispose=(await import('./index')).installWebNavigation(router,pinia)
  await router.push('/posts/42?private=secret#section-one');await vi.waitFor(()=>expect(events).toHaveLength(1))
  await router.push('/archive');await router.push('/posts/42');await router.push('/posts/42#section-two')
  expect(events.map(event=>event.path)).toEqual(['/posts/42','/archive','/posts/42']);expect(JSON.stringify(events)).not.toContain('secret')
  await vi.waitFor(()=>expect(window._hmt?.filter(item=>item[0]==='_trackPageview')).toEqual([['_trackPageview','/posts/42'],['_trackPageview','/archive'],['_trackPageview','/posts/42']]))
  expect(document.querySelector<HTMLScriptElement>('#baidu-analytics')?.src).toBe('https://hm.baidu.com/hm.js?'+'a'.repeat(32))
})
it('当前页面标题随配置变化，旧页面不能覆盖新路由',async()=>{
  dispose=(await import('./index')).installWebNavigation(router,pinia);await router.push('/posts/42')
  const title=await import('../lib/page-title'),site=(await import('../stores/site')).useSiteStore(pinia)
  title.setArticleTitle(router,'标题42','/posts/42');site.config.site_title='站名';await vi.waitFor(()=>expect(document.title).toBe('标题42 - 站名'))
  await router.push('/about');title.setArticleTitle(router,'过期标题','/posts/42');await vi.waitFor(()=>expect(document.title).toBe('关于 - 站名'))
})
