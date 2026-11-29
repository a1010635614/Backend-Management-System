import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {createPinia,setActivePinia} from 'pinia'
import {http} from '../lib/http'
import {useArticleStore} from './articles'
beforeEach(()=>setActivePinia(createPinia()));afterEach(()=>vi.restoreAllMocks())
it('保留revision保护：迟到的成功和失败不能覆盖最新结果或loading',async()=>{
  const pending:{resolve:(value:any)=>void;reject:(error:Error)=>void}[]=[]
  vi.spyOn(http,'get').mockImplementation(()=>new Promise((resolve,reject)=>pending.push({resolve,reject})))
  const store=useArticleStore(),first=store.load(1,'旧'),second=store.load(2,'新','','tech')
  pending[0]!.resolve({data:{items:[{id:1}],total:1}});await first;expect(store.loading).toBe(true);expect(store.posts).toEqual([])
  pending[1]!.resolve({data:{items:[{id:2}],total:12}});await second;expect(store.posts[0]?.id).toBe(2);expect(store.loading).toBe(false)
  const stale=store.load(1,'旧错误'),latest=store.load(1,'最新')
  pending[3]!.resolve({data:{items:[{id:3}],total:1}});await latest;pending[2]!.reject(new Error('旧错误'));await stale
  expect(store.posts[0]?.id).toBe(3);expect(store.error).toBe('');expect(store.loading).toBe(false)
})
