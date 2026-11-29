import hljs from 'highlight.js/lib/core'
import python from 'highlight.js/lib/languages/python'
import javascript from 'highlight.js/lib/languages/javascript'
import typescript from 'highlight.js/lib/languages/typescript'
import json from 'highlight.js/lib/languages/json'
import bash from 'highlight.js/lib/languages/bash'
import sql from 'highlight.js/lib/languages/sql'
import xml from 'highlight.js/lib/languages/xml'
import css from 'highlight.js/lib/languages/css'
import yaml from 'highlight.js/lib/languages/yaml'
import dockerfile from 'highlight.js/lib/languages/dockerfile'
import './highlight.css'

for(const [name,grammar] of Object.entries({python,javascript,typescript,json,bash,sql,xml,css,yaml,dockerfile}))hljs.registerLanguage(name,grammar)
const aliases:Record<string,string>={py:'python',js:'javascript',ts:'typescript',sh:'bash',shell:'bash',html:'xml',yml:'yaml',docker:'dockerfile'}
export const languages=new Set(['python','javascript','typescript','json','bash','sql','xml','css','yaml','dockerfile'])
export function codeLanguage(info:string){const name=info.trim().split(/\s+/)[0]?.toLowerCase()||'';const canonical=aliases[name]||name;return languages.has(canonical)?canonical:''}
export function highlightCode(source:string,info:string){
  const language=codeLanguage(info)
  if(!language||source.length>50_000)return '' // markdown-it escapes the original text.
  try{return hljs.highlight(source,{language,ignoreIllegals:true}).value}catch{return ''}
}
