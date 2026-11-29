import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {asset,defaultResponse,mountRoute,post,settle} from '../test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
const clipboard=Object.getOwnPropertyDescriptor(navigator,'clipboard')
const scrollDescriptor=Object.getOwnPropertyDescriptor(HTMLElement.prototype,'scrollIntoView')
beforeEach(()=>vi.spyOn(window,'scrollTo').mockImplementation(()=>{}))
afterEach(async()=>{await page?.dispose();page=undefined;if(clipboard)Object.defineProperty(navigator,'clipboard',clipboard);else delete (navigator as any).clipboard;if(scrollDescriptor)Object.defineProperty(HTMLElement.prototype,'scrollIntoView',scrollDescriptor);else delete (HTMLElement.prototype as any).scrollIntoView;vi.restoreAllMocks();vi.unstubAllGlobals()})
it('真实委托复制纯文本、有反馈，正文不能注入活动HTML或按钮',async()=>{
  const write=vi.fn().mockResolvedValue(undefined);Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:write}})
  page=await mountRoute('/posts/42',config=>config.url==='/posts/42'?{...post,content:'## 中文\n\n<script>x</script>\n<img onerror=alert(1)>\n[坏](javascript:alert(1))\n<button onclick=alert(1)>伪造</button>\n```html\n<script>alert(1)</script>\n```'}:defaultResponse(config))
  await vi.waitFor(()=>expect(document.querySelector('button.code-copy')).not.toBeNull())
  expect(document.querySelector('.markdown-body script,.markdown-body [onclick],.markdown-body [onerror],.markdown-body a[href^="javascript:"]')).toBeNull()
  const button=document.querySelector('button.code-copy') as HTMLButtonElement;expect(button.hasAttribute('onclick')).toBe(false);button.click()
  await vi.waitFor(()=>expect(write).toHaveBeenCalledWith('<script>alert(1)</script>\n'));expect(button.textContent).toBe('已复制')
})
it('TOC中文hash在正文就绪后滚动，hash跳转不重复请求文章或增加阅读量',async()=>{
  const scroll=vi.fn();vi.stubGlobal('IntersectionObserver',class{observe=vi.fn();disconnect=vi.fn();constructor(..._args:any[]){}})
  Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,writable:true,value:scroll})
  page=await mountRoute('/posts/42#'+encodeURIComponent('section-中文标题'))
  await vi.waitFor(()=>expect(scroll).toHaveBeenCalled());await vi.waitFor(()=>expect(document.querySelector('.desktop-toc a')).not.toBeNull())
  const next=document.querySelectorAll<HTMLAnchorElement>('.desktop-toc a')[1]!;next.click()
  await vi.waitFor(()=>expect(page!.router.currentRoute.value.hash).toBe('#section-小节'))
  const sharedHref=page.router.resolve({path:'/posts/42',hash:page.router.currentRoute.value.hash}).href
  expect(sharedHref).toBe('/posts/42#'+encodeURIComponent('section-小节'))
  expect(sharedHref).not.toContain('%25')
  await settle();expect(page.requests.filter(item=>item.url==='/posts/42')).toHaveLength(1);expect(page.requests.filter(item=>item.url==='/posts/42/view')).toHaveLength(1)
  expect(document.querySelector('.desktop-toc [aria-current]')?.textContent).toBe('小节')
})
it('正文图片放大可ESC或遮罩关闭，关闭和离开页面恢复滚动',async()=>{
  page=await mountRoute('/posts/42',config=>config.url==='/posts/42'?{...post,content:`[[asset:${asset}]]`,attachments:[{id:asset,filename:'图片.png',contentType:'image/png',size:12,url:'/api/media/'+asset}]}:defaultResponse(config))
  await vi.waitFor(()=>expect(document.querySelector('.markdown-body img')).not.toBeNull())
  ;(document.querySelector('.markdown-body img') as HTMLElement).click();await vi.waitFor(()=>expect(document.querySelector('[role="dialog"]')).not.toBeNull());expect(document.body.style.overflow).toBe('hidden')
  document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));await settle();expect(document.querySelector('[role="dialog"]')).toBeNull();expect(document.body.style.overflow).not.toBe('hidden')
  ;(document.querySelector('.markdown-body img') as HTMLElement).click();await settle();(document.querySelector('.lightbox') as HTMLElement).click();await settle();expect(document.querySelector('[role="dialog"]')).toBeNull()
  ;(document.querySelector('.markdown-body img') as HTMLElement).click();await settle();await page.router.push('/archive');await settle();expect(document.body.style.overflow).not.toBe('hidden')
})
it('剪贴板拒绝有失败反馈，观察器在页面离开时释放',async()=>{
  const disconnect=vi.fn(),observe=vi.fn();vi.stubGlobal('IntersectionObserver',class{observe=observe;disconnect=disconnect;constructor(..._args:any[]){}})
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:vi.fn().mockRejectedValue(new Error('denied'))}})
  page=await mountRoute('/posts/42');await vi.waitFor(()=>expect(observe).toHaveBeenCalled())
  ;(document.querySelector('button.code-copy') as HTMLButtonElement).click();await vi.waitFor(()=>expect(document.querySelector('button.code-copy')?.textContent).toBe('复制失败'))
  await page.router.push('/archive');await settle();expect(disconnect).toHaveBeenCalled()
})
