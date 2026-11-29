import {describe,expect,it} from 'vitest'
import {applyTool,insertText} from './editor-tools'
describe('选区工具栏',()=>{
  it.each(['heading','bold','inline-code','code-block','quote','list','link'] as const)('%s 保留选区两侧内容并返回焦点范围',tool=>{
    const result=applyTool('前文字后',1,3,tool)
    expect(result.content.startsWith('前')).toBe(true);expect(result.content.endsWith('后')).toBe(true)
    expect(result.content.slice(result.start,result.end)).toBe('文字')
  })
  it('空选区提供可替换占位，多行列表逐行处理',()=>{
    const result=applyTool('',0,0,'bold');expect(result.content).toBe('**加粗文字**')
    expect(applyTool('甲\n乙',0,3,'list').content).toBe('- 甲\n- 乙')
    expect(insertText('前后',1,1,'图').content).toBe('前图后')
  })
})
