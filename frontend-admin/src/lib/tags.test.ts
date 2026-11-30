import {expect,it} from 'vitest'
import {normalizeTags} from './tags'

it('中文与全角大小写标签去重；字符数按Unicode码点计算',()=>{
  expect(normalizeTags([' Ｖｕｅ ','vue','中文','Straße','STRASSE'])).toEqual(['strasse','vue','中文'])
  expect(normalizeTags(['😀'.repeat(24)])).toHaveLength(1)
  expect(()=>normalizeTags(['😀'.repeat(25)])).toThrow('24')
})
it('限制8个不同标签且拒绝空白、控制字符、非字符串',()=>{
  expect(normalizeTags(['a','a'])).toEqual(['a'])
  for(const value of [[' '],['a\u0000'],[1],listNine()])expect(()=>normalizeTags(value)).toThrow()
})
function listNine(){return Array.from({length:9},(_,index)=>String(index))}
