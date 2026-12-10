import {afterEach,expect,it,vi} from 'vitest'
import indexHtml from '../index.html?raw'
import {defaultResponse,mountRoute,site} from './test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
afterEach(async()=>{await page?.dispose();vi.restoreAllMocks()})
it('RSS订阅入口和自动发现使用同源API地址',async()=>{
  vi.spyOn(window,'scrollTo').mockImplementation(()=>{})
  page=await mountRoute('/about')
  expect(document.querySelector('.site-footer a[href="/api/rss.xml"]')?.textContent).toBe('RSS 订阅')
  expect(indexHtml).toContain('rel="alternate" type="application/rss+xml"')
})

it.each([site.icp_number, null])('页脚按站点配置展示备案链接 (%s)', async (number) => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  page = await mountRoute('/', config =>
    config.url === '/site/config' ? {...site, icp_number: number} : defaultResponse(config)
  )
  const link = document.querySelector('.site-footer a[href="https://beian.miit.gov.cn/"]')
  if (number === null) {
    expect(link).toBeNull()
    return
  }
  expect(link?.textContent).toBe(number)
  expect(link?.getAttribute('target')).toBe('_blank')
  expect(link?.getAttribute('rel')).toBe('noopener noreferrer')
})
