import axios from 'axios'
import {http} from './http'
import type {Attachment} from './types'

export function validateUpload(file:File, imageOnly=false) {
  const types=imageOnly?['image/jpeg','image/png','image/webp']:['image/jpeg','image/png','image/webp','application/pdf']
  if(!types.includes(file.type)||file.size<=0||file.size>10*1024*1024)throw new Error(imageOnly?'请选择不超过10MiB的 JPG、PNG、WebP 图片':'支持 JPG、PNG、WebP、PDF，大小不超过10MiB')
}
export async function uploadAsset(file:File, signal:AbortSignal, progress:(value:number)=>void, assertCurrent:()=>void, imageOnly=false) {
  validateUpload(file,imageOnly);assertCurrent()
  const {data}=await http.post<{id:string;uploadUrl:string}>('/uploads/presign',{filename:file.name,contentType:file.type,size:file.size},{signal})
  assertCurrent()
  // No application bearer header is sent to the storage provider.
  await axios.put(data.uploadUrl,file,{signal,headers:{'Content-Type':file.type},timeout:120000,
    onUploadProgress:event=>progress(event.total?Math.round(event.loaded/event.total*95):0)})
  assertCurrent()
  const completed=await http.post<Attachment>(`/uploads/${data.id}/complete`,undefined,{signal})
  assertCurrent();progress(100);return completed.data
}
