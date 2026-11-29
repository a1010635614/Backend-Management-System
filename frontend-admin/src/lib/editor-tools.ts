export type EditorTool='heading'|'bold'|'inline-code'|'code-block'|'quote'|'list'|'link'
export function insertText(content:string,start:number,end:number,text:string) {
  start=Math.max(0,Math.min(start,content.length));end=Math.max(start,Math.min(end,content.length))
  return {content:content.slice(0,start)+text+content.slice(end),start:start+text.length,end:start+text.length}
}
export function applyTool(content:string,start:number,end:number,tool:EditorTool) {
  const selection=content.slice(start,end)
  const options:Record<EditorTool,[string,string,string]>={heading:['## ','','小标题'],bold:['**','**','加粗文字'],
    'inline-code':['`','`','代码'],'code-block':['\n```\n','\n```\n','代码'],quote:['> ','','引用'],list:['- ','','列表项'],link:['[','](https://example.com)','链接文字']}
  const [prefix,suffix,placeholder]=options[tool],body=selection||placeholder
  const formatted=(tool==='quote'||tool==='list')?body.split('\n').map(line=>prefix+line).join('\n'):prefix+body+suffix
  const result=insertText(content,start,end,formatted)
  return {...result,start:start+prefix.length,end:start+prefix.length+body.length}
}
