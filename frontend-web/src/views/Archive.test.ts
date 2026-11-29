import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {defaultResponse,mountRoute,post} from '../test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
beforeEach(()=>vi.spyOn(window,'scrollTo').mockImplementation(()=>{}));afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('归档跨年按统一时区分组，保持API提供的顺序',async()=>{
  page=await mountRoute('/archive',request=>request.url==='/posts/archive'?[{id:2,title:'新年',category:'技术',category_slug:'tech',created_at:'2025-12-31T20:00:00Z'},{id:1,title:'旧年',category:'技术',category_slug:'tech',created_at:'2025-12-30T20:00:00Z'}]:defaultResponse(request))
  await vi.waitFor(()=>expect(document.querySelectorAll('.archive-year')).toHaveLength(2));expect(document.querySelector('.archive-year h2')?.textContent).toContain('2026')
  expect([...document.querySelectorAll('.archive-title')].map(item=>item.textContent)).toEqual(['新年','旧年'])
})
it('归档错误可重试，空归档提供友好状态',async()=>{
  let failed=true;page=await mountRoute('/archive',request=>{if(request.url==='/posts/archive'){if(failed)throw new Error('归档暂不可用');return []}return defaultResponse(request)})
  await vi.waitFor(()=>expect(document.body.textContent).toContain('归档暂不可用'));failed=false;[...document.querySelectorAll<HTMLButtonElement>('button')].find(button=>button.textContent==='重新加载归档')!.click();await vi.waitFor(()=>expect(document.body.textContent).toContain('故事正在酝酿'))
})
