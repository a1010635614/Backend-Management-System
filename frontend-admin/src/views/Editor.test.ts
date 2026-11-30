import {afterEach,expect,it,vi} from 'vitest'
import {nextTick} from 'vue'
import axios from 'axios'
import {ElMessageBox} from 'element-plus'
import Editor from './Editor.vue'
import {fixtureUser,mountPage,inputValue,clickText,settlePage} from '../lib/page-fixture'
import {draftKey,readDraft,writeDraft} from '../lib/editor-drafts'
import type {EditorDraft} from '../lib/editor-drafts'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
const identifier='f7b273ca-25f4-47bf-b1b7-010781746c61'
const post={id:42,title:'深链接文章',summary:'摘要',content:'前后',category:'技术',category_id:1,cover_asset_id:null,status:'draft',attachments:[],updatedAt:'2026-01-01T00:00:00Z'}
let requests:{url:string;body:any}[]=[]
function handler(config:any){
  const body=typeof config.data==='string'?JSON.parse(config.data):config.data;requests.push({url:config.url,body})
  if(config.url==='/admin/tags')return {items:[{id:1,name:'vue',slug:'tag-1'}],total:1}
  if(config.url==='/admin/categories')return [{id:1,name:'技术',slug:'tech',sort_order:0,count:1}]
  if(config.url==='/admin/posts/42')return config.method==='put'?{...post,...body,tags:(body.tags||[]).map((name:string,index:number)=>({id:index+1,name,slug:`tag-${index+1}`}))}:post
  if(config.url==='/uploads/presign')return {id:identifier,uploadUrl:'https://storage.example.com/upload'}
  if(config.url===`/uploads/${identifier}/complete`)return {id:identifier,filename:'图.png',contentType:'image/png',size:12,url:`/api/media/${identifier}`}
  if(config.url===`/uploads/${identifier}/preview`)return {url:'https://storage.example.com/private-preview'}
  throw new Error('Unexpected '+config.url)
}
async function open(prepare?:()=>void){requests=[];page=await mountPage(Editor,handler,'/articles/42/edit',prepare);await vi.waitFor(()=>expect((document.querySelector('[aria-label="Markdown 正文"]') as HTMLTextAreaElement)?.value).toBeTruthy())}
function transfer(type:'paste'|'drop',file:File){const event=new Event(type,{bubbles:true,cancelable:true});Object.defineProperty(event,type==='paste'?'clipboardData':'dataTransfer',{value:type==='paste'?{items:[{kind:'file',type:file.type,getAsFile:()=>file}]}:{files:[file]}});document.querySelector('textarea')!.dispatchEvent(event)}
afterEach(async()=>{vi.useRealTimers();await page?.dispose();page=undefined;vi.restoreAllMocks();vi.unstubAllGlobals();localStorage.clear()})

it('真实工具栏围绕光标选区插入，不追加到正文末尾',async()=>{
  await open();const input=inputValue('Markdown 正文','前文字后');input.setSelectionRange(1,3);clickText('加粗')
  await nextTick();expect(input.value).toBe('前**文字**后');expect(input.selectionStart).toBe(3);expect(input.selectionEnd).toBe(5)
})
it('标签允许动态创建中文，保存载荷包含标签；置顶开关仅管理员可见',async()=>{
  await open();expect(document.querySelector('[aria-label="首页置顶"]')).not.toBeNull()
  inputValue('文章标签','中文标签')
  await vi.waitFor(()=>expect([...document.querySelectorAll('.el-select-dropdown__item')].some(node=>node.textContent?.includes('中文标签'))).toBe(true))
  ;([...document.querySelectorAll('.el-select-dropdown__item')].find(node=>node.textContent?.includes('中文标签')) as HTMLElement).click()
  inputValue('文章标题','新标签文章');clickText('保存草稿')
  await vi.waitFor(()=>expect(requests.some(item=>item.body?.tags?.includes('中文标签'))).toBe(true))
})
it('editor恢复旧草稿后保存不携带置顶字段，保留服务端标签',async()=>{
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as any);requests=[]
  const server={...post,tags:[{id:2,name:'中文',slug:'tag-2'}],is_pinned:true}
  page=await mountPage(Editor,config=>{
    if(config.url==='/admin/posts/42'&&config.method!=='put')return server
    return handler(config)
  },'/articles/42/edit',()=>writeDraft({version:1,userId:1,postId:'42',savedAt:Date.now()+1000,baseUpdatedAt:post.updatedAt,assets:[],cover:null,form:{title:'旧草稿',summary:'摘要',content:'本地正文',category_id:1,cover_asset_id:null,status:'draft'}}),{...fixtureUser,role:'editor'})
  await vi.waitFor(()=>expect((document.querySelector('textarea') as HTMLTextAreaElement)?.value).toBe('本地正文'))
  expect(document.querySelector('[aria-label="首页置顶"]')).toBeNull();clickText('保存草稿')
  await vi.waitFor(()=>expect(requests.some(item=>item.body?.title==='旧草稿')).toBe(true))
  const payload=requests.find(item=>item.body?.title==='旧草稿')!.body
  expect(payload.tags).toEqual(['中文']);expect(payload).not.toHaveProperty('is_pinned')
})
it('图片粘贴与拖拽完成直传后插入光标，上传时阻止保存发布且不向COS传token',async()=>{
  await open();let finish!:(value:any)=>void
  const put=vi.spyOn(axios,'put').mockImplementationOnce(()=>new Promise(resolve=>finish=resolve)).mockResolvedValue({} as any)
  const input=inputValue('Markdown 正文','前后');input.setSelectionRange(1,1)
  transfer('paste',new File(['image'],'图.png',{type:'image/png'}))
  await vi.waitFor(()=>expect(put).toHaveBeenCalledTimes(1))
  expect((clickText('保存草稿') as HTMLButtonElement).disabled).toBe(true);expect((clickText('发布文章') as HTMLButtonElement).disabled).toBe(true)
  expect(requests.some(item=>item.url==='/admin/posts/42'&&item.body)).toBe(false)
  finish({});await vi.waitFor(()=>expect(input.value).toContain(`[[asset:${identifier}]]`))
  await vi.waitFor(()=>expect((document.querySelector('.editor-actions button') as HTMLButtonElement).disabled).toBe(false))
  expect(put.mock.calls[0]![2]?.headers).toEqual({'Content-Type':'image/png'})
  expect(input.value.startsWith('前\n[[asset:')).toBe(true)
  input.setSelectionRange(0,0);transfer('drop',new File(['image'],'拖拽.png',{type:'image/png'}))
  await vi.waitFor(()=>expect(put).toHaveBeenCalledTimes(2));await vi.waitFor(()=>expect(input.value.startsWith('\n[[asset:')).toBe(true))
})
it('封面未保存时显示本地预览，更换、清空及时回收对象URL',async()=>{
  const NativeURL=URL,revoke=vi.fn();let n=0
  vi.stubGlobal('URL',class extends NativeURL{static createObjectURL=vi.fn(()=>`blob:cover-${++n}`);static revokeObjectURL=revoke})
  vi.spyOn(axios,'put').mockResolvedValue({} as any);await open()
  const input=document.querySelector('[aria-label="选择封面"]') as HTMLInputElement
  for(let i=1;i<=2;i++){
    Object.defineProperty(input,'files',{configurable:true,value:[new File(['image'],'封面.png',{type:'image/png'})]});input.dispatchEvent(new Event('change',{bubbles:true}))
    await vi.waitFor(()=>expect(document.querySelector('img[alt="封面预览"]')?.getAttribute('src')).toBe(`blob:cover-${i}`))
    await vi.waitFor(()=>expect((document.querySelector('.editor-actions button') as HTMLButtonElement).disabled).toBe(false))
  }
  expect(revoke).toHaveBeenCalledWith('blob:cover-1');expect(requests.some(item=>item.url==='/admin/posts/42'&&item.body)).toBe(false)
  clickText('清空封面');await nextTick();expect(revoke).toHaveBeenCalledWith('blob:cover-2');expect(document.querySelector('img[alt="封面预览"]')).toBeNull()
})
it('3秒防抖暂存，正式保存成功清除记录且不影响token',async()=>{
  await open();vi.useFakeTimers();inputValue('文章标题','暂存标题');await nextTick();await vi.advanceTimersByTimeAsync(2999)
  expect(readDraft(1,'42')).toBeNull();await vi.advanceTimersByTimeAsync(2);expect(readDraft(1,'42')?.form.title).toBe('暂存标题')
  vi.useRealTimers();clickText('保存草稿');await vi.waitFor(()=>expect(requests.some(item=>item.url==='/admin/posts/42'&&item.body?.title==='暂存标题')).toBe(true))
  await vi.waitFor(()=>expect(readDraft(1,'42')).toBeNull());expect(localStorage.getItem('blog-token')).toBe('fixture-token')
})
it.each([true,false])('重新进入提供恢复/丢弃选择：恢复=%s',async restore=>{
  const confirm=vi.spyOn(ElMessageBox,'confirm');if(restore)confirm.mockResolvedValue('confirm' as any);else confirm.mockRejectedValue('cancel')
  const draft:EditorDraft={version:1,userId:1,postId:'42',savedAt:Date.now()+10000,baseUpdatedAt:post.updatedAt,form:{title:'本地标题',summary:'摘要',content:'本地正文',category_id:1,cover_asset_id:null,status:'draft'},assets:[],cover:null}
  await open(()=>writeDraft(draft));await vi.waitFor(()=>expect(confirm).toHaveBeenCalled())
  await vi.waitFor(()=>expect((document.querySelector('textarea') as HTMLTextAreaElement).value).toBe(restore?'本地正文':'前后'))
  if(!restore)expect(localStorage.getItem(draftKey(1,'42'))).toBeNull()
})
it('会话退出取消上传和防抖，迟到响应不能插入旧用户正文',async()=>{
  await open();let finish!:(value:any)=>void;vi.spyOn(axios,'put').mockImplementation(()=>new Promise(resolve=>finish=resolve))
  transfer('paste',new File(['image'],'图.png',{type:'image/png'}));await vi.waitFor(()=>expect(finish).toBeDefined())
  page!.auth.reset();await settlePage();finish({});await settlePage()
  expect((document.querySelector('textarea') as HTMLTextAreaElement).value).toBe('前后');expect(readDraft(1,'42')).toBeNull()
})
