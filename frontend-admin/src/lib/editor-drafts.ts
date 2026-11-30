import type {Attachment} from './types'
import {normalizeTags} from './tags'
export interface EditorForm {title:string;summary:string;content:string;category_id:number|null;cover_asset_id:string|null;status:'draft'|'published';tags?:string[];is_pinned?:boolean}
export interface EditorDraft {version:1;userId:number;postId:string;form:EditorForm;assets:Attachment[];cover:Attachment|null;savedAt:number;baseUpdatedAt:string}
export function draftKey(userId:number,postId:string){return `blog-editor-draft:v1:${userId}:${postId}`}
const uuid=/^[a-f0-9-]{36}$/
export function readDraft(userId:number,postId:string,fallback?:Pick<EditorForm,'tags'|'is_pinned'>):EditorDraft|null {
  try{
    const raw=localStorage.getItem(draftKey(userId,postId));if(!raw||raw.length>600_000)return null
    const value=JSON.parse(raw) as EditorDraft,form=value.form
    if(value.version!==1||value.userId!==userId||value.postId!==postId||!Number.isFinite(value.savedAt)||typeof value.baseUpdatedAt!=='string'||!form)return null
    if(typeof form.title!=='string'||form.title.length>180||typeof form.summary!=='string'||form.summary.length>500||typeof form.content!=='string'||form.content.length>200_000)return null
    if(!['draft','published'].includes(form.status)||(form.category_id!==null&&(!Number.isInteger(form.category_id)||form.category_id<=0))||(form.cover_asset_id!==null&&!uuid.test(form.cover_asset_id)))return null
    const asset=(item:Attachment)=>item&&uuid.test(item.id)&&typeof item.filename==='string'&&typeof item.contentType==='string'&&typeof item.size==='number'
    if(!Array.isArray(value.assets)||value.assets.length>50||!value.assets.every(asset)||(value.cover!==null&&!asset(value.cover)))return null
    const extra:Pick<EditorForm,'tags'|'is_pinned'>={}
    if('tags' in form)extra.tags=normalizeTags(form.tags)
    else if(fallback?.tags)extra.tags=[...fallback.tags]
    if('is_pinned' in form){if(typeof form.is_pinned!=='boolean')return null;extra.is_pinned=form.is_pinned}
    else if(typeof fallback?.is_pinned==='boolean')extra.is_pinned=fallback.is_pinned
    return {version:1,userId,postId,savedAt:value.savedAt,baseUpdatedAt:value.baseUpdatedAt,
      form:{title:form.title,summary:form.summary,content:form.content,category_id:form.category_id,cover_asset_id:form.cover_asset_id,status:form.status,...extra},
      assets:value.assets.map(cleanAsset),cover:value.cover?cleanAsset(value.cover):null}
  }catch{return null}
}
function cleanAsset(asset:Attachment):Attachment {return {id:asset.id,filename:asset.filename,contentType:asset.contentType,size:asset.size,url:`/api/media/${asset.id}`}}
export function writeDraft(value:EditorDraft) {
  const clean={...value,assets:value.assets.map(cleanAsset),cover:value.cover?cleanAsset(value.cover):null}
  localStorage.setItem(draftKey(value.userId,value.postId),JSON.stringify(clean))
}
export function removeDraft(userId:number,postId:string){localStorage.removeItem(draftKey(userId,postId))}
