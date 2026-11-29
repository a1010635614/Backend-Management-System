import {afterEach,expect,it,vi} from 'vitest'
import {ElMessageBox} from 'element-plus'
import Categories from './Categories.vue'
import {mountPage,inputValue,clickText,settlePage} from '../lib/page-fixture'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('中文名称可留空slug直接创建，并显示后端生成标识',async()=>{
  const calls:any[]=[],items:any[]=[]
  page=await mountPage(Categories,config=>{
    if(config.method==='get')return items.map(item=>({...item}))
    const value=JSON.parse(config.data);calls.push(value);items.push({id:3,...value,slug:'category-3',count:0});return items[0]
  },'/page')
  inputValue('分类名称','中文分类');document.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
  await vi.waitFor(()=>expect(calls).toHaveLength(1));expect(calls[0].slug).toBeNull();await vi.waitFor(()=>expect(document.body.textContent).toContain('category-3'))
  inputValue('分类标识','中文');await settlePage();expect((clickText('创建分类') as HTMLButtonElement).disabled).toBe(true)
  await vi.waitFor(()=>expect(document.body.textContent).toContain('仅允许小写英文'))
})
it('被引用分类删除失败保留列表并显示业务错误',async()=>{
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as any)
  page=await mountPage(Categories,config=>{if(config.method==='delete')throw new Error('分类仍被文章引用');return [{id:1,name:'技术',slug:'tech',sort_order:0,count:1}]},'/page')
  await vi.waitFor(()=>expect(document.body.textContent).toContain('tech'));clickText('删除')
  await vi.waitFor(()=>expect(document.body.textContent).toContain('分类仍被文章引用'));expect(document.body.textContent).toContain('技术')
})
