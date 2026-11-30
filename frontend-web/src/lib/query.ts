import type {LocationQuery} from 'vue-router'
const first=(value:LocationQuery[string])=>typeof value==='string'?value:Array.isArray(value)?value.find(item=>typeof item==='string')||'':''
export function articleQuery(query:LocationQuery){
  const number=Number(first(query.page))
  return {page:Number.isSafeInteger(number)&&number>0?number:1,q:first(query.q).trim().slice(0,100),category:first(query.category).trim().slice(0,60),tag:first(query.tag).trim().slice(0,64),category_slug:first(query.category_slug).trim().toLowerCase().slice(0,60)}
}
export function mediaUrl(identifier:string|null|undefined){return identifier&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(identifier)?'/api/media/'+identifier:''}
export function displayDate(value:string){const date=new Date(value);return Number.isNaN(date.valueOf())?'日期未知':new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(date)}
export function displayYear(value:string){const date=new Date(value);return Number.isNaN(date.valueOf())?'日期未知':new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric'}).format(date)}
