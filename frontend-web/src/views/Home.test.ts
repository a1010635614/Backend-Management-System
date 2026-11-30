import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {defaultResponse,mountRoute,post,settle} from '../test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
beforeEach(()=>vi.spyOn(window,'scrollTo').mockImplementation(()=>{}));afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('URL深链接恢复分类/搜索/页码，操作写回URL且筛选重置页码',async()=>{
  page=await mountRoute('/?q=搜索&category_slug=tech&page=2')
  await vi.waitFor(()=>expect(document.querySelector('.post-card')).not.toBeNull())
  expect(page.requests.find(item=>item.url==='/posts')?.params).toMatchObject({q:'搜索',category_slug:'tech',page:2})
  const input=document.querySelector<HTMLInputElement>('#search')!;expect(input.value).toBe('搜索');input.value='新关键词';input.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('form.search-form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
  await vi.waitFor(()=>expect(page!.router.currentRoute.value.query.q).toBe('新关键词'));expect(page.router.currentRoute.value.query.page).toBeUndefined()
  const all=[...document.querySelectorAll<HTMLButtonElement>('.categories button')].find(button=>button.textContent==='全部')!;all.click();await vi.waitFor(()=>expect(page!.router.currentRoute.value.query.category_slug).toBeUndefined())
  expect(document.body.textContent).toContain('作者昵称');expect(document.body.textContent).toContain('3 分钟阅读')
})
it('标签、分类、搜索和页码组合恢复；标签切换只重置页码并保留其他条件',async()=>{
  page=await mountRoute('/?tag=tag-1&q=技术&category_slug=tech&page=2',config=>config.url==='/posts'?{items:[{...post,is_pinned:true,tags:[{id:1,name:'中文标签',slug:'tag-1'}]}],total:12}:defaultResponse(config))
  await vi.waitFor(()=>expect(document.querySelector('.pin-badge')).not.toBeNull())
  expect(page.requests.find(item=>item.url==='/posts')?.params).toMatchObject({tag:'tag-1',category_slug:'tech',q:'技术',page:2})
  expect(document.querySelector('.post-tags a')?.getAttribute('href')).toContain('tag=tag-1')
  ;([...document.querySelectorAll('.tag-cloud button')].find(button=>button.textContent==='全部标签') as HTMLButtonElement).click()
  await vi.waitFor(()=>expect(page!.router.currentRoute.value.query.tag).toBeUndefined())
  expect(page.router.currentRoute.value.query).toMatchObject({q:'技术',category_slug:'tech'});expect(page.router.currentRoute.value.query.page).toBeUndefined()
})
it('列表错误可重试，空页可返回第一页，旧名称链接继续传到API',async()=>{
  let fail=true
  page=await mountRoute('/?category=技术&page=3',config=>{if(config.url==='/posts'){if(fail)throw new Error('网络暂不可用');return {items:[],total:0,page:3,pageSize:9}}return defaultResponse(config)})
  await vi.waitFor(()=>expect(document.body.textContent).toContain('网络暂不可用'));expect(page.requests.find(item=>item.url==='/posts')?.params.category).toBe('技术')
  fail=false;[...document.querySelectorAll<HTMLButtonElement>('button')].find(button=>button.textContent==='重新加载')!.click();await vi.waitFor(()=>expect(document.body.textContent).toContain('返回第一页'))
})
it('404提供回首页入口，折叠菜单随导航关闭',async()=>{
  page=await mountRoute('/does-not-exist');await vi.waitFor(()=>expect(document.querySelector('.not-found h1')).not.toBeNull())
  ;(document.querySelector('.menu-toggle') as HTMLButtonElement).click();await settle();expect(document.querySelector('.menu-toggle')?.getAttribute('aria-expanded')).toBe('true')
  ;(document.querySelector('.not-found a') as HTMLElement).click();await vi.waitFor(()=>expect(page!.router.currentRoute.value.path).toBe('/'))
  expect(document.querySelector('.menu-toggle')?.getAttribute('aria-expanded')).toBe('false')
})
