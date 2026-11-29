import {afterEach,expect,it,vi} from 'vitest'
import SiteSettings from './SiteSettings.vue'
import {mountPage,inputValue,clickText,settlePage} from '../lib/page-fixture'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
const config=()=>({site_title:'纸间',site_subtitle:'副标题',announcement:null,icp_number:null,footer_links:[] as {name:string;url:string}[],about_markdown:null})
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('关于页实时预览清洗危险HTML和链接，保存完整站点配置',async()=>{
  const writes:any[]=[]
  page=await mountPage(SiteSettings,request=>{if(request.method==='put'){const data=JSON.parse(request.data);writes.push(data);return data}return config()},'/page')
  await vi.waitFor(()=>expect((document.querySelector('[aria-label="站点标题"]') as HTMLInputElement)?.value).toBe('纸间'))
  inputValue('关于页 Markdown','# 关于\n\n<script>alert(1)</script>\n[x](javascript:alert(1))\n<img src=x onerror=alert(1)>');await settlePage()
  const preview=document.querySelector('[data-testid="about-preview"]')!;expect(preview.querySelector('h1')?.textContent).toBe('关于');expect(preview.querySelector('script,img[onerror],a[href^="javascript:"]')).toBeNull()
  inputValue('站点标题','新标题');document.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
  await vi.waitFor(()=>expect(writes).toHaveLength(1));expect(writes[0].site_title).toBe('新标题')
})
it('最多20条链接，并保留后端危险链接错误提示',async()=>{
  const value=config();value.footer_links=Array.from({length:20},(_,index)=>({name:`链接${index}`,url:'https://example.com'}))
  page=await mountPage(SiteSettings,request=>{if(request.method==='put')throw new Error('链接仅支持合法的 HTTP/HTTPS 地址');return value},'/page')
  await vi.waitFor(()=>expect(document.querySelectorAll('.footer-link-row')).toHaveLength(20));expect((clickText('添加链接') as HTMLButtonElement).disabled).toBe(true)
  inputValue('链接地址1','javascript:alert(1)');document.querySelector('form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}))
  await vi.waitFor(()=>expect(document.body.textContent).toContain('链接仅支持合法的 HTTP/HTTPS 地址'))
})
