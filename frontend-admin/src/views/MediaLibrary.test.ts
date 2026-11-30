import {afterEach,expect,it,vi} from 'vitest'
import axios,{AxiosError} from 'axios'
import {ElMessageBox} from 'element-plus'
import MediaLibrary from './MediaLibrary.vue'
import {mountPage,clickText,inputValue} from '../lib/page-fixture'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
const id='f7b273ca-25f4-47bf-b1b7-010781746c61'
const asset={id,filename:'图片.png',state:'ready',content_type:'image/png',size:12,created_at:'2026-01-01',uploader:{id:1,nickname:'作者'},reference_count:0,references:{post_content:0,post_cover:0,user_avatar:0,site_about:0},preview_path:`/api/uploads/${id}/preview`,delete_after:'2026-01-01',can_delete:true,delete_blocked_reason:null}
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks();vi.unstubAllGlobals()})
it('开关关闭禁用删除；过滤、复制及非图片/非ready占位不发预览请求',async()=>{
  const requests:any[]=[],copy=vi.fn().mockResolvedValue(undefined)
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:copy}})
  page=await mountPage(MediaLibrary,config=>{requests.push(config);return {items:[{...asset,state:'pending',preview_path:null,can_delete:false,delete_blocked_reason:'附件清理尚未启用'}],total:1,page:1,cleanup_enabled:false}},'/page')
  await vi.waitFor(()=>expect(document.querySelector('.media-grid')).not.toBeNull())
  expect((clickText('删除附件') as HTMLButtonElement).disabled).toBe(true)
  expect(document.querySelector('.media-grid img')).toBeNull();expect(requests.every(item=>item.url==='/admin/assets')).toBe(true)
  clickText('复制引用');await vi.waitFor(()=>expect(copy).toHaveBeenCalledWith(`[[asset:${id}]]`))
  inputValue('搜索附件','图片');clickText('失败附件');await vi.waitFor(()=>expect(requests.some(item=>item.params.state==='rejected'&&item.params.q==='图片')).toBe(true))
})
it('deleting可确认重试，503保持本地token且防重复点击',async()=>{
  const requests:any[]=[];let finish!:(value:unknown)=>void
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as any)
  page=await mountPage(MediaLibrary,config=>{
    requests.push(config)
    if(config.method==='delete')return new Promise((resolve,reject)=>finish=()=>reject(new AxiosError('503','ERR_BAD_RESPONSE',config,undefined,{config,status:503,statusText:'unavailable',headers:{},data:{detail:'COS 暂不可用'}})))
    return {items:[{...asset,state:'deleting',preview_path:null}],total:1,page:1,cleanup_enabled:true}
  },'/page')
  await vi.waitFor(()=>expect(document.querySelector('.media-grid')).not.toBeNull());clickText('重试清理')
  await vi.waitFor(()=>expect(finish).toBeDefined());clickText('重试清理');expect(requests.filter(item=>item.method==='delete')).toHaveLength(1)
  finish(undefined);await vi.waitFor(()=>expect(document.body.textContent).toContain('COS 暂不可用'));expect(localStorage.getItem('blog-token')).toBe('fixture-token')
})
it('引用阻止删除；图片Blob在筛选和卸载时回收',async()=>{
  const NativeURL=URL,revoke=vi.fn();let n=0
  vi.stubGlobal('URL',class extends NativeURL{static createObjectURL=vi.fn(()=>`blob:media-${++n}`);static revokeObjectURL=revoke})
  vi.spyOn(axios,'get').mockResolvedValue({data:new Blob(['png'],{type:'image/png'})})
  page=await mountPage(MediaLibrary,config=>config.url?.endsWith('/preview')?{url:'https://storage.example.com/private'}:{items:[{...asset,reference_count:1,can_delete:false,delete_blocked_reason:'附件仍被引用'}],total:1,page:1,cleanup_enabled:true},'/page')
  await vi.waitFor(()=>expect(document.querySelector('.media-grid')).not.toBeNull());expect((clickText('删除附件') as HTMLButtonElement).disabled).toBe(true)
  clickText('预览图片');await vi.waitFor(()=>expect(document.querySelector('.media-preview')?.getAttribute('src')).toBe('blob:media-1'))
  clickText('未引用附件');await vi.waitFor(()=>expect(revoke).toHaveBeenCalledWith('blob:media-1'))
  await vi.waitFor(()=>expect([...document.querySelectorAll('button')].some(button=>button.textContent?.trim()==='预览图片')).toBe(true))
  clickText('预览图片');await vi.waitFor(()=>expect(document.querySelector('.media-preview')?.getAttribute('src')).toBe('blob:media-2'))
  await page.dispose();page=undefined;expect(revoke).toHaveBeenCalledWith('blob:media-2')
})
