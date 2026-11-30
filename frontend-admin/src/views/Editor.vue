<script setup lang="ts">
import {computed,nextTick,onBeforeUnmount,reactive,ref,watch} from 'vue'
import {onBeforeRouteLeave,onBeforeRouteUpdate,useRoute,useRouter} from 'vue-router'
import {ElMessage,ElMessageBox} from 'element-plus'
import type {FormInstance,FormRules,InputInstance} from 'element-plus'
import {http,errorMessage} from '../lib/http'
import {useAuthStore} from '../stores/auth'
import {readToken} from '../lib/session'
import {renderMarkdown} from '../lib/markdown'
import {uploadAsset,validateUpload} from '../lib/uploads'
import {applyTool,insertText} from '../lib/editor-tools'
import type {EditorTool} from '../lib/editor-tools'
import {draftKey,readDraft,removeDraft,writeDraft} from '../lib/editor-drafts'
import type {EditorForm} from '../lib/editor-drafts'
import type {Attachment,Category,Page,Post,Tag} from '../lib/types'
import {normalizeTags} from '../lib/tags'

const auth=useAuthStore(),editingSession=auth.token,userId=auth.user!.id
const route=useRoute(),router=useRouter(),formRef=ref<FormInstance>(),bodyInput=ref<InputInstance>()
const fileInput=ref<HTMLInputElement>(),coverInput=ref<HTMLInputElement>()
const empty=():EditorForm=>({title:'',summary:'',category_id:null,cover_asset_id:null,content:'',status:'draft',tags:[],is_pinned:false})
const form=reactive<EditorForm>(empty()),categories=ref<Category[]>([]),assets=ref<Attachment[]>([]),cover=ref<Attachment|null>(null)
const previews=ref<Record<string,string>>({}),localCover=ref(''),baseline=ref(''),baseUpdatedAt=ref('')
const tagOptions=ref<Tag[]>([]),tagError=ref(''),tagsLoading=ref(false)
const tagNames=computed(()=>[...new Set([...(form.tags||[]),...tagOptions.value.map(item=>item.name)])])
let tagRequest=0
let validTags:string[]=[]
async function loadTags(q='',version=generation){
  const request=++tagRequest;tagsLoading.value=true
  try{const {data}=await http.get<Page<Tag>>('/admin/tags',{params:{q,page_size:100},signal:controller.signal});current(version);if(request===tagRequest){tagOptions.value=data.items;tagError.value=''}}
  catch{if(request===tagRequest&&version===generation)tagError.value='标签选项暂不可用，仍可直接输入新标签'}
  finally{if(request===tagRequest)tagsLoading.value=false}
}
function changeTags(){try{form.tags=normalizeTags(form.tags);validTags=[...form.tags]}catch(failure){form.tags=[...validTags];ElMessage.error(errorMessage(failure))}}
const loading=ref(false),saving=ref(false),pending=ref(0),progress=ref(0),error=ref(''),previewError=ref(''),draftNotice=ref(''),draftConflict=ref(false)
const html=computed(()=>renderMarkdown(form.content,assets.value,previews.value))
const dirty=computed(()=>!!baseline.value&&JSON.stringify(form)!==baseline.value)
const coverPreview=computed(()=>localCover.value||(form.cover_asset_id?previews.value[form.cover_asset_id]||'':''))
const tools:{label:string;key:EditorTool}[]=[{label:'标题',key:'heading'},{label:'加粗',key:'bold'},{label:'行内代码',key:'inline-code'},{label:'代码块',key:'code-block'},{label:'引用',key:'quote'},{label:'列表',key:'list'},{label:'链接',key:'link'}]
const rules:FormRules={title:[{required:true,message:'请填写文章标题',trigger:'blur'}],summary:[{required:true,message:'请填写文章摘要',trigger:'blur'}],content:[{required:true,message:'请写一点内容',trigger:'blur'}]}
let active=true,generation=0,controller=new AbortController(),timer:ReturnType<typeof setTimeout>|undefined,queue=Promise.resolve(),postKey='new',restoring=false
function current(version=generation){if(!active||version!==generation||auth.token!==editingSession||readToken()!==editingSession||auth.user?.id!==userId||controller.signal.aborted)throw new Error('编辑会话已变化')}
function cancelTimer(){if(timer)clearTimeout(timer);timer=undefined}
function releaseCover(){if(localCover.value)URL.revokeObjectURL(localCover.value);localCover.value=''}
function persist(){
  cancelTimer()
  if(loading.value||saving.value||draftConflict.value)return
  try{current();if(!dirty.value){removeDraft(userId,postKey);return}writeDraft({version:1,userId,postId:postKey,form:{...form},assets:assets.value,cover:cover.value,savedAt:Date.now(),baseUpdatedAt:baseUpdatedAt.value});draftNotice.value='本地草稿已暂存'}
  catch(failure){if(auth.token===editingSession)draftNotice.value='本地暂存失败，请及时手动保存：'+errorMessage(failure)}
}
watch(form,()=>{cancelTimer();if(!loading.value&&!restoring&&!saving.value&&!draftConflict.value)timer=setTimeout(persist,3000)},{deep:true,flush:'sync'})
async function refreshPreviews(version=generation){
  previewError.value=''
  const ids=[...new Set([...assets.value.map(item=>item.id),...(form.cover_asset_id?[form.cover_asset_id]:[])])]
  for(let offset=0;offset<ids.length;offset+=4){
    await Promise.all(ids.slice(offset,offset+4).map(async id=>{
      try{const {data}=await http.get<{url:string}>(`/uploads/${id}/preview`,{signal:controller.signal});current(version);previews.value[id]=data.url}
      catch{if(version===generation&&active)previewError.value='部分附件预览暂不可用，可稍后刷新。'}
    }))
    if(version!==generation||!active)return
  }
}
watch(()=>route.params.id,async id=>{
  cancelTimer();controller.abort();controller=new AbortController();generation++;queue=Promise.resolve();pending.value=0;releaseCover()
  const version=generation
  postKey=id?String(id):'new';loading.value=true;error.value='';draftNotice.value='';draftConflict.value=false
  assets.value=[];cover.value=null;previews.value={};baseUpdatedAt.value='';Object.assign(form,empty());baseline.value=JSON.stringify(form)
  try{
    const result=await http.get<Category[]>('/admin/categories',{signal:controller.signal});current(version);categories.value=result.data
    if(id){
      const {data}=await http.get<Post>(`/admin/posts/${id}`,{signal:controller.signal});current(version)
      Object.assign(form,{title:data.title,summary:data.summary,category_id:data.category_id??null,cover_asset_id:data.cover_asset_id??null,content:data.content||'',status:data.status,tags:(data.tags||[]).map(item=>item.name),is_pinned:!!data.is_pinned})
      assets.value=data.attachments||[];cover.value=data.cover||null;baseUpdatedAt.value=data.updatedAt||''
    }
    baseline.value=JSON.stringify(form)
    const draft=readDraft(userId,postKey,form)
    if(draft&&auth.user?.role!=='admin')draft.form.is_pinned=form.is_pinned
    if(draft&&JSON.stringify(draft.form)!==baseline.value&&(draft.savedAt>Date.parse(baseUpdatedAt.value||'1970-01-01')||draft.baseUpdatedAt!==baseUpdatedAt.value)){
      restoring=true
      try{
        await ElMessageBox.confirm(draft.baseUpdatedAt!==baseUpdatedAt.value?'服务端版本已变化，恢复将使用本地内容，请核对后再保存。':'检测到较新的本地草稿，是否恢复？','本地草稿',
          {confirmButtonText:'恢复草稿',cancelButtonText:'丢弃',showClose:false,closeOnClickModal:false,closeOnPressEscape:false})
        current(version);Object.assign(form,draft.form);assets.value=draft.assets;cover.value=draft.cover;draftNotice.value='已恢复本地草稿，请核对后保存'
      }catch{if(version===generation&&auth.token===editingSession)removeDraft(userId,postKey)}finally{restoring=false}
    }else if(draft){removeDraft(userId,postKey)}
    current(version);validTags=[...(form.tags||[])];void refreshPreviews(version);void loadTags('',version)
  }catch(failure){if(version===generation&&auth.token===editingSession)error.value=errorMessage(failure)}
  finally{if(version===generation)loading.value=false}
},{immediate:true})

async function setContent(result:{content:string;start:number;end:number}){
  if(result.content.length>200000){ElMessage.error('正文长度超过上限');return}
  form.content=result.content;await nextTick();bodyInput.value?.textarea?.focus();bodyInput.value?.textarea?.setSelectionRange(result.start,result.end)
}
function selection(){const input=bodyInput.value?.textarea;return {start:input?.selectionStart??form.content.length,end:input?.selectionEnd??form.content.length}}
function tool(key:EditorTool){const {start,end}=selection();void setContent(applyTool(form.content,start,end,key))}
function queueFiles(files:File[],isCover=false){
  if(loading.value||saving.value)return
  for(const file of files){
    try{validateUpload(file,isCover)}catch(failure){ElMessage.error(errorMessage(failure));continue}
    const version=generation;pending.value++
    queue=queue.then(async()=>{
      current(version)
      if(!isCover&&assets.value.length>=50)throw new Error('每篇文章最多关联50个附件')
      progress.value=0
      const asset=await uploadAsset(file,controller.signal,value=>{if(version===generation)progress.value=value},()=>current(version),isCover)
      current(version)
      if(isCover){releaseCover();localCover.value=URL.createObjectURL(file);cover.value=asset;form.cover_asset_id=asset.id}
      else{assets.value.push(asset);const {start,end}=selection();await setContent(insertText(form.content,start,end,`\n[[asset:${asset.id}]]\n`))}
      await refreshPreviews(version)
    }).catch(failure=>{if(version===generation&&auth.token===editingSession)ElMessage.error(errorMessage(failure))})
      .finally(()=>{if(version===generation)pending.value--})
  }
}
function choose(event:Event,isCover=false){const input=event.target as HTMLInputElement;const files=Array.from(input.files||[]);input.value='';queueFiles(files,isCover)}
function paste(event:ClipboardEvent){const files=Array.from(event.clipboardData?.items||[]).filter(item=>item.kind==='file'&&item.type.startsWith('image/')).map(item=>item.getAsFile()).filter((file):file is File=>!!file);if(files.length){event.preventDefault();queueFiles(files)}}
function drop(event:DragEvent){const files=Array.from(event.dataTransfer?.files||[]).filter(file=>file.type.startsWith('image/'));if(files.length){event.preventDefault();queueFiles(files)}}
function clearCover(){if(pending.value||saving.value)return;releaseCover();cover.value=null;form.cover_asset_id=null}
async function save(status:'draft'|'published'){
  if(saving.value||loading.value||pending.value){ElMessage.warning('请等待上传完成');return}
  saving.value=true;cancelTimer();const version=generation,key=postKey
  try{
    if(!await formRef.value?.validate().catch(()=>false))return
    current(version)
    form.tags=normalizeTags(form.tags||[])
    const payload={...form,tags:form.tags,status}
    if(auth.user?.role!=='admin')delete payload.is_pinned
    const response=key!=='new'?await http.put<Post>(`/admin/posts/${key}`,payload,{signal:controller.signal}):await http.post<Post>('/admin/posts',payload,{signal:controller.signal})
    current(version);form.status=status;form.tags=(response.data.tags||[]).map(item=>item.name);form.is_pinned=!!response.data.is_pinned;baseline.value=JSON.stringify(form);baseUpdatedAt.value=response.data.updatedAt
    try{removeDraft(userId,key)}catch{draftNotice.value='已保存到服务器，但本地草稿清理失败'}
    draftConflict.value=false;ElMessage.success(status==='published'?'文章已发布':'草稿已保存')
    if(key==='new')await router.replace(`/articles/${response.data.id}/edit`)
  }catch(failure){if(version===generation&&auth.token===editingSession)ElMessage.error(errorMessage(failure))}
  finally{saving.value=false}
}
async function leave(){
  if(!auth.token||auth.token!==editingSession||(!dirty.value&&!pending.value)||saving.value)return true
  try{await ElMessageBox.confirm(pending.value?'上传尚未完成，离开将取消上传。是否离开？':'文章有尚未保存的修改，确定离开？','未保存的修改',{confirmButtonText:'离开',cancelButtonText:'继续编辑',type:'warning'});persist();return true}catch{return false}
}
onBeforeRouteLeave(leave);onBeforeRouteUpdate(leave)
function beforeUnload(event:BeforeUnloadEvent){if(auth.token===editingSession&&(dirty.value||pending.value)){persist();event.preventDefault();event.returnValue=''}}
function otherDraft(event:StorageEvent){if(event.storageArea===localStorage&&event.key===draftKey(userId,postKey)){cancelTimer();draftConflict.value=true;draftNotice.value='其他标签页更新了此文章的本地草稿，请核对后再决定保存或继续暂存。'}}
watch(()=>auth.token,token=>{if(token!==editingSession){cancelTimer();controller.abort();generation++;pending.value=0;releaseCover();if(restoring)ElMessageBox.close()}})
window.addEventListener('beforeunload',beforeUnload);window.addEventListener('storage',otherDraft)
onBeforeUnmount(()=>{persist();active=false;generation++;cancelTimer();controller.abort();releaseCover();if(restoring)ElMessageBox.close();window.removeEventListener('beforeunload',beforeUnload);window.removeEventListener('storage',otherDraft)})
</script>

<template>
  <section v-loading="loading">
    <div class="page-heading"><div><p class="section-kicker">WRITE YOUR STORY</p><h1>{{route.params.id?'继续这篇故事':'新的一页，从这里开始'}}</h1><p>Markdown 写作，支持图片粘贴、拖拽和本地防丢暂存。</p></div>
      <div class="editor-actions"><el-button :loading="saving" :disabled="loading||!!error||pending>0||saving" @click="save('draft')">保存草稿</el-button><el-button type="primary" :loading="saving" :disabled="loading||!!error||pending>0||saving" @click="save('published')">{{form.status==='published'?'保存并发布':'发布文章'}}</el-button></div>
    </div>
    <el-alert v-if="error" :title="error" type="error" :closable="false"/>
    <p v-if="draftNotice" role="status">{{draftNotice}} <el-button v-if="draftConflict" text @click="draftConflict=false;persist()">保留本页并继续暂存</el-button></p>
    <el-form v-if="!error" ref="formRef" :model="form" :rules="rules" :disabled="saving||loading" label-position="top">
      <el-card shadow="never" class="editor-info"><el-form-item label="文章标题" prop="title"><el-input v-model="form.title" aria-label="文章标题" maxlength="180" show-word-limit/></el-form-item>
        <div class="editor-info-row"><el-form-item label="文章分类"><el-select v-model="form.category_id" clearable placeholder="未分类" aria-label="文章分类" @clear="form.category_id=null"><el-option v-for="item in categories" :key="item.id" :value="item.id" :label="item.name"/></el-select></el-form-item><el-form-item label="摘要" prop="summary"><el-input v-model="form.summary" aria-label="摘要" maxlength="500" show-word-limit/></el-form-item></div>
        <el-form-item label="文章封面"><div><img v-if="coverPreview" :src="coverPreview" alt="封面预览" class="cover-preview"/><p v-else>{{form.cover_asset_id?'封面预览暂不可用':'未设置封面'}}</p><input ref="coverInput" type="file" aria-label="选择封面" accept="image/jpeg,image/png,image/webp" hidden @change="choose($event,true)"/><el-button :disabled="saving||pending>0||loading" @click="coverInput?.click()">上传或更换封面</el-button><el-button :disabled="saving||pending>0" @click="clearCover">清空封面</el-button><p class="editor-help">JPG / PNG / WebP · 10MiB 以内；草稿封面仅授权预览。</p></div></el-form-item>
        <el-form-item label="文章标签"><el-select v-model="form.tags" multiple filterable allow-create remote :remote-method="loadTags" :loading="tagsLoading" :multiple-limit="8" default-first-option aria-label="文章标签" placeholder="选择或输入标签" @change="changeTags"><el-option v-for="name in tagNames" :key="name" :label="name" :value="name"/></el-select><p class="editor-help">最多8个，每个1～24个字符；英文统一小写，中文可直接输入。</p><p v-if="tagError" role="status">{{tagError}}</p></el-form-item>
        <el-form-item v-if="auth.user?.role==='admin'" label="首页置顶"><el-switch v-model="form.is_pinned" aria-label="首页置顶"/></el-form-item>
      </el-card>
      <div class="editor-grid"><el-card shadow="never"><template #header><div class="card-heading"><span>Markdown 正文</span></div><div class="editor-toolbar" role="toolbar" aria-label="Markdown 工具栏"><el-button v-for="item in tools" :key="item.key" text size="small" :disabled="loading||saving" @mousedown.prevent @click="tool(item.key)">{{item.label}}</el-button><el-button text size="small" :disabled="loading||saving" @mousedown.prevent @click="fileInput?.click()">插入附件</el-button></div></template>
          <input ref="fileInput" type="file" multiple aria-label="选择正文附件" accept="image/jpeg,image/png,image/webp,application/pdf" hidden @change="choose($event)"/>
          <div v-if="pending>0" role="status"><p>正在上传，剩余 {{pending}} 个；请等待完成后保存。</p><el-progress :percentage="progress"/></div>
          <el-form-item prop="content" class="content-field"><el-input ref="bodyInput" v-model="form.content" aria-label="Markdown 正文" type="textarea" :autosize="{minRows:22,maxRows:40}" maxlength="200000" placeholder="# 故事的开头" @paste="paste" @drop="drop" @dragover.prevent/></el-form-item><p class="editor-help">可粘贴或拖拽图片；附件单个不超过10MiB。</p>
        </el-card><el-card shadow="never"><template #header><div class="card-heading"><span>阅读预览</span><el-button text size="small" @click="refreshPreviews()">刷新附件预览</el-button></div></template><el-alert v-if="previewError" :title="previewError" type="warning" :closable="false"/><div v-if="form.content" class="markdown-body" v-html="html"></div><el-empty v-else description="写下第一个字，预览会在这里展开" :image-size="100"/></el-card></div>
    </el-form>
  </section>
</template>
