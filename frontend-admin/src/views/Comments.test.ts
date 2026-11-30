import {afterEach,expect,it,vi} from 'vitest'
import {ElMessageBox} from 'element-plus'
import Comments from './Comments.vue'
import {mountPage,inputValue,clickText,settlePage} from '../lib/page-fixture'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
const item={id:1,post_id:42,post_title:'文章',author_nickname:'访客',author_email:'visitor@example.com',content:'<img src=x onerror=alert(1)>',status:'pending',root_id:null}
it('后台显示审核邮箱和纯文本，组合查询与确认操作有效',async()=>{
 const requests:any[]=[];vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as any)
 page=await mountPage(Comments,config=>{requests.push(config);return config.method==='get'?{items:[item],total:1,page:1}:{}},'/page')
 await vi.waitFor(()=>expect(document.body.textContent).toContain('visitor@example.com'));expect(document.querySelector('img')).toBeNull()
 inputValue('审核关键词','关键词');document.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));await vi.waitFor(()=>expect(requests.some(r=>r.params?.q==='关键词')).toBe(true))
 clickText('通过');await vi.waitFor(()=>expect(requests.some(r=>r.method==='patch'&&JSON.parse(r.data).status==='approved')).toBe(true));expect(ElMessageBox.confirm).toHaveBeenCalled()
})
it('取消确认不删除，服务端403保留列表并提示',async()=>{
 const requests:any[]=[];const confirm=vi.spyOn(ElMessageBox,'confirm').mockRejectedValue('cancel')
 page=await mountPage(Comments,config=>{requests.push(config);if(config.method!=='get')throw new Error('只能审核本人文章下的评论');return {items:[item],total:1,page:1}},'/page')
 await vi.waitFor(()=>expect(document.body.textContent).toContain('访客'));clickText('删除');await vi.waitFor(()=>expect(confirm).toHaveBeenCalled());expect(requests.some(r=>r.method==='delete')).toBe(false)
 await settlePage();confirm.mockResolvedValue('confirm' as any);clickText('驳回');await vi.waitFor(()=>expect(document.body.textContent).toContain('只能审核本人文章'));expect(document.body.textContent).toContain('访客')
})
