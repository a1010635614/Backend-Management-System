import {defineStore} from 'pinia'
import {ref} from 'vue'
import {http,errorMessage} from '../lib/http'
import type {SiteConfig} from '../lib/types'
export const defaultSite=():SiteConfig=>({site_title:'纸间',site_subtitle:'记录生活与思考',announcement:null,icp_number:null,footer_links:[],about_markdown:null})
export function safeExternalUrl(value:unknown):value is string {
  if(typeof value!=='string'||value.length>2048||/[\s\\\x00-\x1f\x7f]/.test(value))return false
  try{const url=new URL(value);return ['http:','https:'].includes(url.protocol)&&!!url.hostname&&!url.username&&!url.password}catch{return false}
}
function normalize(value:unknown):SiteConfig {
  const source=(value&&typeof value==='object'?value:{}) as Record<string,unknown>,defaults=defaultSite()
  const text=(key:string,max:number)=>typeof source[key]==='string'?(source[key] as string).trim().slice(0,max)||null:null
  const links=Array.isArray(source.footer_links)?source.footer_links:[]
  return {site_title:text('site_title',120)||defaults.site_title,site_subtitle:text('site_subtitle',300)||defaults.site_subtitle,
    announcement:text('announcement',1000),icp_number:text('icp_number',100),about_markdown:text('about_markdown',200000),
    footer_links:links.slice(0,20).filter(item=>item&&typeof item.name==='string'&&item.name.trim()&&safeExternalUrl(item.url)).map(item=>({name:item.name.trim().slice(0,60),url:item.url}))}
}
export const useSiteStore=defineStore('site',()=>{
  const config=ref(defaultSite()),ready=ref(false),error=ref(''),pageTitle=ref('日常与远方')
  let pending:Promise<void>|null=null,loadedAt=0,lastAttempt:number|null=null
  async function load(force=false){
    if(pending)return pending
    if(!force&&((ready.value&&Date.now()-loadedAt<300000)||(lastAttempt!==null&&Date.now()-lastAttempt<30000)))return
    lastAttempt=Date.now()
    const task=(async()=>{try{const {data}=await http.get('/site/config');config.value=normalize(data);ready.value=true;error.value='';loadedAt=Date.now()}catch(failure){error.value=errorMessage(failure)}})()
    pending=task;try{await task}finally{if(pending===task)pending=null}
  }
  return {config,ready,error,pageTitle,load}
})
