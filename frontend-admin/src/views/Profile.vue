<script setup lang="ts">
import {computed,onBeforeUnmount,reactive,ref} from 'vue'
import axios from 'axios'
import {ElMessage} from 'element-plus'
import {useAuthStore} from '../stores/auth'
import {http,errorMessage} from '../lib/http'
import {readToken} from '../lib/session'
import type {Attachment} from '../lib/types'

const auth=useAuthStore()
const form=reactive({nickname:auth.user?.nickname||'',bio:auth.user?.bio||'',avatar_asset_id:auth.user?.avatar_asset_id||null as string|null})
const saving=ref(false), uploading=ref(false), error=ref(''), input=ref<HTMLInputElement>()
const localPreview=ref('')
let mounted=true
function sameSession(session:string){if(!mounted||auth.token!==session||readToken()!==session)throw new Error('会话已变化，请重试')}
const preview=computed(()=>localPreview.value||(form.avatar_asset_id?`/api/media/${form.avatar_asset_id}`:''))
function releasePreview(){if(localPreview.value)URL.revokeObjectURL(localPreview.value);localPreview.value=''}
function clearAvatar(){releasePreview();form.avatar_asset_id=null}
async function upload(event:Event){
  const target=event.target as HTMLInputElement,file=target.files?.[0];target.value=''
  if(!file)return
  if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size<=0||file.size>10*1024*1024){error.value='头像支持 JPG、PNG、WebP，大小不超过10MiB';return}
  const session=auth.token
  uploading.value=true;error.value=''
  let objectUrl=''
  try{
    const {data}=await http.post<{id:string;uploadUrl:string}>('/uploads/presign',{filename:file.name,contentType:file.type,size:file.size})
    sameSession(session)
    await axios.put(data.uploadUrl,file,{headers:{'Content-Type':file.type},timeout:120000})
    sameSession(session)
    const {data:asset}=await http.post<Attachment>(`/uploads/${data.id}/complete`)
    sameSession(session)
    objectUrl=URL.createObjectURL(file)
    releasePreview();localPreview.value=objectUrl;form.avatar_asset_id=asset.id
  }catch(failure){if(objectUrl && localPreview.value!==objectUrl)URL.revokeObjectURL(objectUrl);error.value=errorMessage(failure)}
  finally{uploading.value=false}
}
async function save(){
  saving.value=true;error.value=''
  try{
    const user=await auth.saveProfile({...form})
    form.nickname=user.nickname||'';form.bio=user.bio||'';form.avatar_asset_id=user.avatar_asset_id
    releasePreview();ElMessage.success('个人资料已保存')
  }catch(failure){error.value=errorMessage(failure)}finally{saving.value=false}
}
onBeforeUnmount(()=>{mounted=false;releasePreview()})
</script>
<template><section><div class="page-heading"><div><h1>个人设置</h1><p>更新你的昵称、头像和简介。</p></div></div><el-alert v-if="error" :title="error" type="error" show-icon :closable="false"/><el-form label-position="top" @submit.prevent="save"><el-form-item label="昵称"><el-input v-model="form.nickname" maxlength="64" show-word-limit :placeholder="auth.user?.email.split('@')[0]"/></el-form-item><el-form-item label="简介"><el-input v-model="form.bio" type="textarea" maxlength="300" show-word-limit/></el-form-item><el-form-item label="头像"><div><img v-if="preview" :src="preview" alt="头像预览" width="96" height="96" style="object-fit:cover;border-radius:50%"/><p v-else>未设置头像</p><input ref="input" aria-label="选择头像文件" type="file" accept="image/jpeg,image/png,image/webp" hidden @change="upload"/><el-button :loading="uploading" :disabled="saving" @click="input?.click()">上传或更换头像</el-button><el-button :disabled="uploading||saving" @click="clearAvatar">清空头像</el-button><p>上传后请点击保存，才会更新公开头像。</p></div></el-form-item><el-button native-type="submit" type="primary" :loading="saving" :disabled="uploading">保存个人资料</el-button></el-form></section></template>
