import {describe,expect,it} from 'vitest'
import {renderMarkdown} from './markdown'
import {renderDocument} from './markdown'

function parse(source:string){return new DOMParser().parseFromString(source,'text/html').body}
describe('Markdown rendering security',()=>{
  it.each(['py','js','ts','sh','shell','html','yml'])('白名单别名 %s 正确高亮且代码中的HTML不执行',alias=>{
    const sample=alias==='html'?'<script onerror="alert(1)">x</script>':alias==='yml'?'name: "value"':'const value = "hello"; # comment'
    const output=parse(renderMarkdown('```'+alias+'\n'+sample+'\n```'))
    expect(output.querySelector('code')?.className).toContain('hljs');expect(output.querySelector('span[class^="hljs-"]')).not.toBeNull()
    expect(output.querySelector('script,[onerror],[onclick],a[href^="javascript:"]')).toBeNull()
    expect(output.querySelector('code')?.textContent).toContain(sample)
  })
  it('中文、重复及危险标题生成稳定唯一锚点，目录只有纯文本',()=>{
    const source='## 中文标题\n### 中文标题\n## 中文标题-2\n## constructor\n## <img src=x onerror=alert(1)>\n## [坏](javascript:alert(1))'
    const first=renderDocument(source),second=renderDocument(source)
    expect(first.toc).toEqual(second.toc);expect(new Set(first.toc.map(item=>item.id)).size).toBe(first.toc.length)
    expect(first.toc.every(item=>item.id.startsWith('section-'))).toBe(true)
    const output=parse(first.html);expect(output.querySelectorAll('h2[id],h3[id]')).toHaveLength(first.toc.length)
    expect(output.querySelector('img[onerror],script,[onclick],a[href^="javascript:"]')).toBeNull()
  })
  it('未知或超长围栏安全降级，恶意语言名不能成为属性',()=>{
    const source='<img src=x onerror=alert(1)>'
    const output=parse(renderMarkdown('```unknown" onclick="alert(1)\n'+source+'\n```\n```py\n'+ 'x'.repeat(50001)+'\n```'))
    expect(output.querySelector('img,[onclick],[onerror]')).toBeNull();expect(output.querySelector('code')?.textContent).toContain(source)
  })
  it('renders real Markdown structure while blocking raw HTML and active links',()=>{
    const output=parse(renderMarkdown('# 标题\n\n**加粗**\n\n<script>alert(1)</script>\n<img src=x onerror=alert(1)>\n[危险链接](javascript:alert(1))'))
    expect(output.querySelector('h1')?.textContent).toBe('标题')
    expect(output.querySelector('strong')?.textContent).toBe('加粗')
    expect(output.querySelector('script,[onerror],a[href^="javascript:"]')).toBeNull()
  })
  it('does not let attachment filenames inject links or attributes',()=>{
    const id='f7b273ca-25f4-47bf-b1b7-010781746c61'
    const output=parse(renderMarkdown(`[[asset:${id}]]`,[{id,filename:'x](javascript:alert(1))<img onerror=alert(2)>',contentType:'image/png',size:10,url:'javascript:alert(3)'}]))
    expect(output.querySelector('img')?.getAttribute('src')).toBe(`/api/media/${id}`)
    expect(output.querySelector('script,[onerror],a[href^="javascript:"]')).toBeNull()
  })
  it('sanitizes unsafe preview protocols and keeps code samples as text',()=>{
    const id='f7b273ca-25f4-47bf-b1b7-010781746c61'
    const html=renderMarkdown(`[[asset:${id}]]\n\n\`\`\`html\n<svg onload=alert(1)>\n\`\`\``,[{id,filename:'file.pdf',contentType:'application/pdf',size:10,url:'/api/media/'+id}],{[id]:'javascript:alert(1)'})
    const output=parse(html)
    expect(output.querySelector('a[href^="javascript:"],svg,[onload]')).toBeNull()
    expect(output.querySelector('pre code')?.textContent).toContain('<svg onload=alert(1)>')
  })
})
