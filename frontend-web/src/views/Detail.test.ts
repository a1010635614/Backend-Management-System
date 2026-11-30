import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {asset,defaultResponse,mountRoute,post,responseError,settle} from '../test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
beforeEach(()=>vi.spyOn(window,'scrollTo').mockImplementation(()=>{}));afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('展示封面作者与相邻导航，站点名异步到达后文章标题保持准确',async()=>{
  let config!:(value:unknown)=>void
  page=await mountRoute('/posts/42',request=>request.url==='/site/config'?new Promise(resolve=>config=resolve):request.url==='/posts/42'?{...post,cover_asset_id:asset}:defaultResponse(request))
  await vi.waitFor(()=>expect(document.querySelector('.neighbor-posts')).not.toBeNull());expect(document.title).toBe('测试文章 - 纸间')
  config({...defaultResponse({url:'/site/config'}) as object,site_title:'新站名'});await vi.waitFor(()=>expect(document.title).toBe('测试文章 - 新站名'))
  expect(document.querySelector('.detail-cover img')?.getAttribute('src')).toBe('/api/media/'+asset);expect(document.body.textContent).toContain('作者昵称');expect(document.body.textContent).toContain('较新文章')
})
it('过期详情响应不能覆盖新页面或标题；503可重试而404显示未找到',async()=>{
  let old!:(value:unknown)=>void,fail=true
  page=await mountRoute('/posts/42',request=>{if(request.url==='/posts/42')return new Promise(resolve=>old=resolve);if(request.url==='/posts/43'&&fail)return responseError(request,503,'临时不可用');return defaultResponse(request)})
  await page.router.push('/posts/43');await vi.waitFor(()=>expect(document.body.textContent).toContain('临时不可用'));old({...post,title:'迟到旧标题'});await settle();expect(document.title).not.toContain('迟到旧标题')
  fail=false;[...document.querySelectorAll<HTMLButtonElement>('button')].find(button=>button.textContent==='重新加载文章')!.click();await vi.waitFor(()=>expect(document.querySelector('.reading-head h1')?.textContent).toBe('测试文章'))
})
it('未公开或不存在文章返回404，不显示空白封面块',async()=>{
  page=await mountRoute('/posts/404',request=>request.url==='/posts/404'?responseError(request,404,'文章不存在'):defaultResponse(request))
  await vi.waitFor(()=>expect(document.body.textContent).toContain('这篇文章暂未公开或已不存在'));expect(document.querySelector('.detail-cover')).toBeNull();expect(document.title).toBe('文章未找到 - 测试纸间')
})
it('详情标签与置顶使用安全文本和真实筛选链接',async()=>{
  page=await mountRoute('/posts/42',request=>request.url==='/posts/42'?{...post,is_pinned:true,tags:[{id:1,name:'<img onerror=alert(1)>',slug:'tag-1'}]}:defaultResponse(request))
  await vi.waitFor(()=>expect(document.querySelector('.post-tags a')).not.toBeNull())
  expect(document.querySelector('.post-tags img')).toBeNull();expect(document.querySelector('.post-tags a')?.textContent).toContain('<img onerror=')
  expect(document.querySelector('.post-tags a')?.getAttribute('href')).toBe('/?tag=tag-1');expect(document.querySelector('.pin-badge')?.textContent).toBe('置顶')
})
