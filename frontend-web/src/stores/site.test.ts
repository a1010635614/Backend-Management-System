import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {createPinia,setActivePinia} from 'pinia'
import {http} from '../lib/http'
import {useSiteStore} from './site'
beforeEach(()=>{setActivePinia(createPinia());localStorage.clear()})
afterEach(()=>vi.restoreAllMocks())
it('合并配置请求并缓存，失败时使用安全默认值且允许手动重试',async()=>{
  const get=vi.spyOn(http,'get').mockRejectedValueOnce(new Error('offline')).mockResolvedValue({data:{site_title:'新站',footer_links:[]}})
  const store=useSiteStore();await Promise.all([store.load(),store.load()]);expect(get).toHaveBeenCalledTimes(1)
  expect(store.config.site_title).toBe('纸间');expect(store.error).toBe('offline')
  await store.load(true);expect(store.config.site_title).toBe('新站');await store.load();expect(get).toHaveBeenCalledTimes(2)
})
it('丢弃危险外链并限制配置字段，文本不作为HTML解释',async()=>{
  vi.spyOn(http,'get').mockResolvedValue({data:{site_title:' <script>x</script> ',footer_links:[{name:'坏链接',url:'javascript:alert(1)'},{name:'有效',url:'https://example.com'}],announcement:' 公告 '}})
  const store=useSiteStore();await store.load();expect(store.config.footer_links).toEqual([{name:'有效',url:'https://example.com'}]);expect(store.config.announcement).toBe('公告');expect(store.config.site_title).toBe('<script>x</script>')
})
