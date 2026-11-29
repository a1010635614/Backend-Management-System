import MarkdownIt from 'markdown-it'
import DOMPurify from 'dompurify'
import type {Attachment,TocItem} from './types'
import {codeLanguage,highlightCode,languages} from './highlight'

const markdown=new MarkdownIt({html:false,linkify:true,breaks:true,highlight:highlightCode})
const purifier=DOMPurify(window)
purifier.addHook('uponSanitizeAttribute',(node,data)=>{
  if(data.attrName==='class'){
    const allowed=data.attrValue.split(/\s+/).filter(name=>
      (node.nodeName==='CODE'&&(name==='hljs'||(name.startsWith('language-')&&languages.has(name.slice(9)))))||
      (node.nodeName==='SPAN'&&(/^hljs-[a-z0-9_-]+$/.test(name)||['function_','class_','language_'].includes(name))))
    data.attrValue=allowed.join(' ');if(!data.attrValue)data.keepAttr=false
  }
  if(data.attrName==='id'&&(!['H2','H3'].includes(node.nodeName)||!data.attrValue.startsWith('section-')))data.keepAttr=false
})
markdown.renderer.rules.fence=(tokens,index,options)=>{
  const token=tokens[index]!,language=codeLanguage(token.info),code=highlightCode(token.content,token.info)||markdown.utils.escapeHtml(token.content)
  return `<pre><code class="hljs${language?' language-'+language:''}">${code}</code></pre>\n`
}
export function renderDocument(content:string,attachments:Attachment[]=[],previews:Record<string,string>={}){
  const assets=new Map(attachments.map(asset=>[asset.id,asset]))
  const source=content.replace(/\[\[asset:([a-f0-9-]{36})\]\]/g,(_,id:string)=>{
    const asset=assets.get(id);if(!asset)return '\n附件暂不可用\n'
    const label=asset.filename.replace(/[\\[\]()]/g,'\\$&'),url=previews[id]||`/api/media/${id}`
    return asset.contentType.startsWith('image/')?`\n![${label}](${url})\n`:`\n[下载 ${label}](${url})\n`
  })
  const tokens=markdown.parse(source,{}),toc:TocItem[]=[],used=new Set<string>()
  for(let index=0;index<tokens.length;index++){
    const token=tokens[index]!
    if(token.type!=='heading_open'||!['h2','h3'].includes(token.tag))continue
    const inline=tokens[index+1],text=(inline?.children||[]).map(child=>['text','code_inline','image'].includes(child.type)?child.content:child.type==='softbreak'?' ':'').join('').trim()
    const slug=Array.from(text.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'-').replace(/^-|-$/g,'')).slice(0,60).join('')||'heading'
    const base='section-'+slug;let id=base,n=2;while(used.has(id))id=base+'-'+n++
    used.add(id);token.attrSet('id',id);toc.push({id,text:text||'未命名章节',level:token.tag==='h2'?2:3})
  }
  return {html:purifier.sanitize(markdown.renderer.render(tokens,markdown.options,{}),{
    USE_PROFILES:{html:true},ALLOW_DATA_ATTR:false,FORBID_TAGS:['style','script','iframe','form','input','button'],FORBID_ATTR:['style','srcdoc','name'],
  }),toc}
}
export function renderMarkdown(content:string,attachments:Attachment[]=[],previews:Record<string,string>={}){return renderDocument(content,attachments,previews).html}
