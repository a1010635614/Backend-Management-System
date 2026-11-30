<script setup lang="ts">
import {onBeforeUnmount,onMounted,reactive,ref,watch} from 'vue'
import axios from 'axios'
import {ElMessage,ElMessageBox} from 'element-plus'
import {http,errorMessage} from '../lib/http'
import {useAuthStore} from '../stores/auth'
import type {MediaAsset,AssetPage} from '../lib/types'
const auth=useAuthStore(),items=ref<MediaAsset[]>([]),page=ref(1),total=ref(0),enabled=ref(false),loading=ref(false),error=ref('')
const filters=reactive({state:'',media_type:'',unreferenced:'',q:''}),busy=reactive<Record<string,boolean>>({})
const preview=ref(''),previewName=ref(''),previewOpen=ref(false),previewLoading=ref(false),previewError=ref('')
let revision=0,previewRevision=0,controller:AbortController|undefined,previewController:AbortController|undefined,active=true
const states:Record<string,string>={pending:'待上传确认',ready:'可用',rejected:'校验失败',deleting:'待清理'}
function clearPreview(){previewRevision++;previewController?.abort();if(preview.value)URL.revokeObjectURL(preview.value);preview.value='';previewName.value='';previewError.value='';previewOpen.value=false;previewLoading.value=false}
async function load(next=1){clearPreview();controller?.abort();controller=new AbortController();const version=++revision;loading.value=true;error.value=''
 try{const {data}=await http.get<AssetPage>('/admin/assets',{signal:controller.signal,params:{page:next,state:filters.state||undefined,media_type:filters.media_type||undefined,unreferenced:filters.unreferenced===''?undefined:filters.unreferenced==='true',q:filters.q.trim()||undefined}});if(version!==revision||!active)return;items.value=data.items;page.value=data.page;total.value=data.total;enabled.value=data.cleanup_enabled}
 catch(failure){if(version===revision&&active&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{if(version===revision)loading.value=false}}
async function showPreview(item:MediaAsset){
 if(!item.preview_path||item.state!=='ready'||!item.content_type.startsWith('image/'))return
 clearPreview();previewController=new AbortController();const signal=previewController.signal,version=previewRevision,session=auth.token
 previewOpen.value=true;previewLoading.value=true;previewName.value=item.filename
 try{const {data}=await http.get<{url:string}>(item.preview_path.replace(/^\/api/,''),{signal});const url=new URL(data.url);if(url.protocol!=='https:')throw new Error('预览地址无效')
 const image=await axios.get<Blob>(url.href,{responseType:'blob',signal,timeout:15000,withCredentials:false,headers:{Authorization:null}})
 if(!active||version!==previewRevision||auth.token!==session||signal.aborted)return
 if(!['image/jpeg','image/png','image/webp'].includes(image.data.type)||image.data.size>10*1024*1024)throw new Error('图片类型或大小无效')
 preview.value=URL.createObjectURL(image.data)
 }catch(failure){if(version===previewRevision&&active&&!signal.aborted)previewError.value=errorMessage(failure)}finally{if(version===previewRevision)previewLoading.value=false}
}
async function copy(item:MediaAsset){try{await navigator.clipboard.writeText(`[[asset:${item.id}]]`);ElMessage.success('引用标记已复制')}catch{ElMessage.warning('复制失败，请手动复制附件编号')}}
async function remove(item:MediaAsset){if(busy[item.id]||!enabled.value||!item.can_delete)return;busy[item.id]=true
 try{await ElMessageBox.confirm(`确定${item.state==='deleting'?'重试清理':'删除附件'}“${item.filename}”？未引用仅指服务器已保存的内容，不包括本地未保存草稿。删除远端文件无法通过数据库备份恢复。`,'安全清理附件',{type:'warning',confirmButtonText:'确认清理',cancelButtonText:'取消'});if(!active)return
 await http.delete(`/admin/assets/${item.id}`,{timeout:45000,signal:controller?.signal});await load(items.value.length===1&&page.value>1?page.value-1:page.value)
 }catch(failure){if(failure!=='cancel'&&failure!=='close'&&active)error.value=errorMessage(failure)}finally{busy[item.id]=false}}
function quick(state:string,orphan:string){filters.state=state;filters.unreferenced=orphan;void load()}
watch(()=>auth.token,()=>{revision++;controller?.abort();clearPreview();items.value=[]})
onMounted(()=>void load());onBeforeUnmount(()=>{active=false;revision++;controller?.abort();clearPreview()})
</script>
<template><section><div class="page-heading"><div><h1>媒体库</h1><p>管理附件与已保存的引用；编辑仅能查看本人上传内容。</p></div><el-button @click="load(page)">刷新</el-button></div>
<el-alert v-if="!enabled&&!loading" title="附件清理尚未启用，当前仅可查看、预览和复制引用。" type="info" :closable="false"/>
<el-alert v-if="error" :title="error" type="error" :closable="false"/>
<form class="media-filters" @submit.prevent="load()"><label>状态<select v-model="filters.state" aria-label="附件状态"><option value="">全部状态</option><option v-for="(label,state) in states" :key="state" :value="state">{{label}}</option></select></label><label>类别<select v-model="filters.media_type" aria-label="媒体类别"><option value="">全部类别</option><option value="image">图片</option><option value="pdf">PDF</option><option value="other">其他</option></select></label><label>引用<select v-model="filters.unreferenced" aria-label="引用筛选"><option value="">全部</option><option value="true">未引用</option><option value="false">已引用</option></select></label><label>文件名<input v-model="filters.q" aria-label="搜索附件" maxlength="100"/></label><el-button native-type="submit" :loading="loading">筛选</el-button></form>
<div class="media-shortcuts"><el-button @click="quick('','true')">未引用附件</el-button><el-button @click="quick('rejected','')">失败附件</el-button><el-button @click="quick('deleting','')">待清理 / 重试</el-button></div>
<p v-if="loading" role="status">正在加载媒体库…</p><div v-else-if="!items.length" class="media-empty"><p>没有符合条件的附件。</p><el-button v-if="error" @click="load(page)">重试</el-button></div>
<div v-else class="media-grid"><el-card v-for="item in items" :key="item.id" shadow="never" class="media-item"><div class="media-placeholder" aria-label="附件类型图标">{{item.content_type==='application/pdf'?'PDF':item.content_type.startsWith('image/')?'图片':'文件'}}</div><h2>{{item.filename}}</h2><p>{{states[item.state]||item.state}} · {{(item.size/1024).toFixed(1)}} KiB</p><p>{{item.uploader.nickname}} · {{new Date(item.created_at).toLocaleDateString('zh-CN')}}</p><p>引用 {{item.reference_count}} 次</p><small>正文 {{item.references.post_content}} · 封面 {{item.references.post_cover}} · 头像 {{item.references.user_avatar}} · 关于 {{item.references.site_about}}</small><div class="media-actions"><el-button v-if="item.preview_path&&item.state==='ready'&&item.content_type.startsWith('image/')" @click="showPreview(item)">预览图片</el-button><el-button @click="copy(item)">复制引用</el-button><el-button v-if="auth.can('assets:delete')" type="danger" plain :loading="busy[item.id]" :disabled="!enabled||!item.can_delete||busy[item.id]" :title="item.delete_blocked_reason||''" @click="remove(item)">{{item.state==='deleting'?'重试清理':'删除附件'}}</el-button></div><p v-if="item.delete_blocked_reason" class="media-reason">{{item.delete_blocked_reason}}</p></el-card></div>
<div class="pagination"><el-button :disabled="page<=1||loading" @click="load(page-1)">上一页</el-button><span>{{page}} / {{Math.max(1,Math.ceil(total/20))}}</span><el-button :disabled="page*20>=total||loading" @click="load(page+1)">下一页</el-button></div>
<el-dialog :model-value="previewOpen" title="授权图片预览" width="min(90vw,760px)" @close="clearPreview" @update:model-value="clearPreview"><p>{{previewName}}</p><p v-if="previewLoading" role="status">加载图片中…</p><p v-if="previewError" role="alert">{{previewError}}</p><img v-if="preview" :src="preview" :alt="previewName" class="media-preview"/></el-dialog>
</section></template>
