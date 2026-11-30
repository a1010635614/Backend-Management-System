import {afterEach,expect,it,vi} from 'vitest'
import indexHtml from '../index.html?raw'
import {mountRoute} from './test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
afterEach(async()=>{await page?.dispose();vi.restoreAllMocks()})
it('RSS订阅入口和自动发现使用同源API地址',async()=>{
  vi.spyOn(window,'scrollTo').mockImplementation(()=>{})
  page=await mountRoute('/about')
  expect(document.querySelector('.site-footer a[href="/api/rss.xml"]')?.textContent).toBe('RSS 订阅')
  expect(indexHtml).toContain('rel="alternate" type="application/rss+xml"')
})
