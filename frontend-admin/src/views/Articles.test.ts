import {afterEach,expect,it,vi} from 'vitest'
import {ElMessageBox} from 'element-plus'
import Articles from './Articles.vue'
import {mountPage,inputValue,clickText} from '../lib/page-fixture'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('搜索发送组合参数；状态操作确认后发送PATCH，进行中防止重复点击',async()=>{
  const requests:any[]=[],post={id:42,title:'测试文章',summary:'摘要',category:'技术',status:'draft',views:1,updatedAt:'2026-01-01'}
  let finish!:(value:unknown)=>void
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as any)
  page=await mountPage(Articles,request=>{
    requests.push(request)
    if(request.url==='/admin/categories')return [{id:1,name:'技术',slug:'tech',sort_order:0,count:1}]
    if(request.method==='patch')return new Promise(resolve=>finish=resolve)
    return {items:[post],total:1,page:1,pageSize:20}
  },'/page')
  await vi.waitFor(()=>expect(document.querySelector('[role="switch"]')).not.toBeNull())
  ;(document.querySelector('[aria-label="状态筛选"]') as HTMLElement).click()
  await vi.waitFor(()=>expect([...document.querySelectorAll('.el-select-dropdown__item')].some(item=>item.textContent==='草稿')).toBe(true))
  ;([...document.querySelectorAll('.el-select-dropdown__item')].find(item=>item.textContent==='草稿') as HTMLElement).click()
  ;(document.querySelector('[aria-label="分类筛选"]') as HTMLElement).click()
  await vi.waitFor(()=>expect([...document.querySelectorAll('.el-select-dropdown__item')].some(item=>item.textContent==='技术')).toBe(true))
  ;([...document.querySelectorAll('.el-select-dropdown__item')].find(item=>item.textContent==='技术') as HTMLElement).click()
  inputValue('搜索文章','  关键词  ');document.querySelector('.article-filters')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
  await vi.waitFor(()=>expect(requests.some(item=>item.params?.q==='关键词'&&item.params.status==='draft'&&item.params.category_id===1)).toBe(true))
  const toggle=document.querySelector('[role="switch"]') as HTMLButtonElement;toggle.click();await vi.waitFor(()=>expect(finish).toBeDefined());toggle.click()
  expect(requests.filter(item=>item.method==='patch')).toHaveLength(1)
  expect(JSON.parse(requests.find(item=>item.method==='patch').data)).toEqual({status:'published'})
  finish({...post,status:'published'});await vi.waitFor(()=>expect(requests.filter(item=>item.url==='/admin/posts').length).toBeGreaterThan(2))
})
it('标签筛选传slug并显示安全标签与置顶标识',async()=>{
  const requests:any[]=[]
  page=await mountPage(Articles,request=>{
    requests.push(request)
    if(request.url==='/admin/tags')return {items:[{id:1,name:'中文',slug:'tag-1'}],total:1}
    if(request.url==='/admin/categories')return []
    return {items:[{id:42,title:'置顶文章',summary:'摘要',category:'技术',status:'draft',views:1,updatedAt:'2026-01-01',is_pinned:true,tags:[{name:'中文',slug:'tag-1'}]}],total:1}
  },'/page')
  await vi.waitFor(()=>expect(document.querySelector('.table-post')?.textContent).toContain('置顶'))
  ;(document.querySelector('[aria-label="标签筛选"]') as HTMLElement).click()
  await vi.waitFor(()=>expect([...document.querySelectorAll('.el-select-dropdown__item')].some(item=>item.textContent==='中文')).toBe(true))
  ;([...document.querySelectorAll('.el-select-dropdown__item')].find(item=>item.textContent==='中文') as HTMLElement).click()
  await vi.waitFor(()=>expect(requests.some(item=>item.url==='/admin/posts'&&item.params.tag==='tag-1'&&item.params.page===1)).toBe(true))
})
