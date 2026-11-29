import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {defaultResponse,mountRoute,site,settle} from '../test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
beforeEach(()=>vi.spyOn(window,'scrollTo').mockImplementation(()=>{}));afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('关于页使用同一清洗管道；公告可关闭，更新后的公告再次显示',async()=>{
  page=await mountRoute('/about',request=>request.url==='/site/config'?{...site,announcement:'公告一',about_markdown:'# 介绍\n<script>alert(1)</script>\n<img src=x onerror=alert(1)>\n[x](javascript:alert(1))'}:defaultResponse(request))
  await vi.waitFor(()=>expect(document.querySelector('.markdown-body h1')?.textContent).toBe('介绍'));expect(document.querySelector('.markdown-body script,.markdown-body [onerror],.markdown-body a[href^="javascript:"]')).toBeNull()
  ;(document.querySelector('[aria-label="关闭公告"]') as HTMLElement).click();await settle();expect(document.querySelector('.announcement')).toBeNull();expect(sessionStorage.getItem('blog-announcement-dismissed')).toBe('公告一')
  page.site.config.announcement='公告二';await settle();expect(document.querySelector('.announcement')?.textContent).toContain('公告二')
  const external=document.querySelector<HTMLAnchorElement>('footer a')!;expect(external.rel).toBe('noopener noreferrer');expect(document.body.textContent).toContain('测试备案号')
})
it('配置失败不阻塞路由和默认介绍',async()=>{
  page=await mountRoute('/about',request=>{if(request.url==='/site/config')throw new Error('配置不可用');return defaultResponse(request)})
  await vi.waitFor(()=>expect(document.body.textContent).toContain('很高兴在这里遇见你'));expect(document.title).toBe('关于 - 纸间');expect(document.querySelector('button')?.textContent).not.toBe('undefined')
})
