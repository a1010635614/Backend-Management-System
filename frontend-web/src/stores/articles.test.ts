import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {createPinia,setActivePinia} from 'pinia'
import {http} from '../lib/http'
import {useArticleStore} from './articles'
beforeEach(()=>setActivePinia(createPinia()));afterEach(()=>vi.restoreAllMocks())
it('保留revision保护：迟到的成功和失败不能覆盖最新结果或loading',async()=>{
  const pending:{resolve:(value:any)=>void;reject:(error:Error)=>void}[]=[]
  vi.spyOn(http,'get').mockImplementation(()=>new Promise((resolve,reject)=>pending.push({resolve,reject})))
  const store=useArticleStore(),first=store.load(1,'旧','','','tag-1'),second=store.load(2,'新','','tech','tag-2')
  expect(vi.mocked(http.get).mock.calls[1]![1]?.params).toMatchObject({tag:'tag-2',category_slug:'tech',q:'新',page:2})
  pending[0]!.resolve({data:{items:[{id:1}],total:1}});await first;expect(store.loading).toBe(true);expect(store.posts).toEqual([])
  pending[1]!.resolve({data:{items:[{id:2}],total:12}});await second;expect(store.posts[0]?.id).toBe(2);expect(store.loading).toBe(false)
  const stale=store.load(1,'旧错误'),latest=store.load(1,'最新')
  pending[3]!.resolve({data:{items:[{id:3}],total:1}});await latest;pending[2]!.reject(new Error('旧错误'));await stale
  expect(store.posts[0]?.id).toBe(3);expect(store.error).toBe('');expect(store.loading).toBe(false)
})
it('标签云失败不阻塞文章；重复加载时只保留最新计数',async()=>{
  const pending:{resolve:(value:any)=>void;reject:(error:Error)=>void}[]=[]
  vi.spyOn(http,'get').mockImplementation(()=>new Promise((resolve,reject)=>pending.push({resolve,reject})))
  const store=useArticleStore(),old=store.loadTags(),latest=store.loadTags()
  pending[1]!.resolve({data:[{id:2,name:'新',slug:'tag-2',count:3}]});await latest
  pending[0]!.reject(new Error('旧错误'));await old
  expect(store.tags[0]?.slug).toBe('tag-2');expect(store.tagError).toBe('');expect(store.error).toBe('')
})
