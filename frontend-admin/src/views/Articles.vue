<script setup lang="ts">
import {onBeforeUnmount,onMounted,reactive,ref} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {Plus,Refresh} from '@element-plus/icons-vue'
import {http,errorMessage} from '../lib/http'
import type {Category,Page,Post,Tag} from '../lib/types'
import {useAuthStore} from '../stores/auth'
const auth=useAuthStore(),items=ref<Post[]>([]),total=ref(0),page=ref(1),loading=ref(false),error=ref('')
const categories=ref<Category[]>([]),filters=reactive({status:'',category_id:null as number|null,q:'',tag:''}),busy=reactive<Record<number,boolean>>({})
const tags=ref<Tag[]>([]),tagError=ref('')
let tagSequence=0,active=true
async function loadTags(q=''){
  const request=++tagSequence
  try{const {data}=await http.get<Page<Tag>>('/admin/tags',{params:{q,page_size:100}});if(active&&request===tagSequence){tags.value=data.items;tagError.value=''}}
  catch{if(active&&request===tagSequence)tagError.value='标签筛选选项加载失败'}
}
let controller:AbortController|undefined,sequence=0
const webUrl=import.meta.env.VITE_WEB_URL||(import.meta.env.DEV?'http://127.0.0.1:5173/':'/')
async function load(){controller?.abort();controller=new AbortController();const version=++sequence;loading.value=true;error.value='';try{const {data}=await http.get<Page<Post>>('/admin/posts',{signal:controller.signal,params:{page:page.value,page_size:20,status:filters.status||undefined,category_id:filters.category_id||undefined,q:filters.q.trim()||undefined,tag:filters.tag||undefined}});if(version===sequence){items.value=data.items;total.value=data.total}}catch(e){if(version===sequence&&!controller.signal.aborted)error.value=errorMessage(e)}finally{if(version===sequence)loading.value=false}}
function filter(){page.value=1;void load()}
async function changeStatus(row:Post){
  if(busy[row.id])return
  busy[row.id]=true
  const status=row.status==='published'?'draft':'published'
  try{await ElMessageBox.confirm(status==='published'?`确定发布《${row.title}》？`:`确定撤回《${row.title}》为草稿？`,'调整发布状态',{confirmButtonText:status==='published'?'发布':'撤回',cancelButtonText:'取消',type:'warning'});await http.patch(`/admin/posts/${row.id}/status`,{status});await load()}
  catch(failure){if(failure!=='cancel'&&failure!=='close')error.value=errorMessage(failure)}finally{busy[row.id]=false}
}
async function remove(id:number,title:string){try{await ElMessageBox.confirm(`确定删除《${title}》？附件文件会保留。`,'删除文章',{type:'warning',confirmButtonText:'删除',cancelButtonText:'取消'});await http.delete(`/admin/posts/${id}`);ElMessage.success('文章已删除');if(items.value.length===1&&page.value>1)page.value--;await load()}catch(e){if(e!=='cancel'&&e!=='close')ElMessage.error(errorMessage(e))}}
onMounted(()=>{void load();void loadTags();void http.get<Category[]>('/admin/categories').then(({data})=>categories.value=data).catch(failure=>error.value=errorMessage(failure))})
onBeforeUnmount(()=>{active=false;tagSequence++;sequence++;controller?.abort()})
</script>
<template><section><div class="page-heading"><div><p class="section-kicker">YOUR JOURNAL</p><h1>文章管理</h1><p>已发布的故事，与尚在酝酿的想法。</p></div><div><el-button :icon="Refresh" @click="load">刷新</el-button><el-button v-if="auth.can('posts:write')" type="primary" :icon="Plus" @click="$router.push('/articles/new')">写文章</el-button></div></div><el-alert v-if="error" :title="error" type="error" show-icon :closable="false"/><form class="article-filters" @submit.prevent="filter"><el-select v-model="filters.status" clearable placeholder="全部状态" aria-label="状态筛选" @change="filter"><el-option label="草稿" value="draft"/><el-option label="已发布" value="published"/></el-select><el-select v-model="filters.category_id" clearable placeholder="全部分类" aria-label="分类筛选" @change="filter"><el-option v-for="item in categories" :key="item.id" :label="item.name" :value="item.id"/></el-select><el-select v-model="filters.tag" clearable filterable remote :remote-method="loadTags" placeholder="全部标签" aria-label="标签筛选" @change="filter"><el-option v-for="item in tags" :key="item.id" :label="item.name" :value="item.slug"/></el-select><span v-if="tagError" role="status">{{tagError}}</span><el-input v-model="filters.q" aria-label="搜索文章" maxlength="100" placeholder="标题或摘要关键词"/><el-button native-type="submit" :loading="loading">搜索</el-button></form><el-card shadow="never"><el-table v-loading="loading" :data="items" empty-text="还没有文章，点击“写文章”记录第一篇故事"><el-table-column label="文章" min-width="260"><template #default="{row}"><div class="table-post"><b><el-tag v-if="row.is_pinned" type="warning" size="small">置顶</el-tag> {{row.title}}</b><div style="display:flex;flex-wrap:wrap;gap:4px;overflow-wrap:anywhere"><el-tag v-for="tag in row.tags||[]" :key="tag.slug" size="small">{{tag.name}}</el-tag></div><small>{{row.summary}}</small></div></template></el-table-column><el-table-column prop="category" label="分类" width="130"/><el-table-column label="状态" width="130"><template #default="{row}"><el-switch v-if="auth.can('posts:write')" :model-value="row.status==='published'" :loading="busy[row.id]" :disabled="busy[row.id]" :aria-label="`切换发布状态 ${row.id}`" @change="changeStatus(row as Post)"/><el-tag :type="row.status==='published'?'success':'info'" effect="plain">{{row.status==='published'?'已发布':'草稿'}}</el-tag></template></el-table-column><el-table-column prop="views" label="阅读" width="80"/><el-table-column label="更新日期" width="130"><template #default="{row}">{{new Date(row.updatedAt).toLocaleDateString('zh-CN')}}</template></el-table-column><el-table-column label="操作" width="190" fixed="right"><template #default="{row}"><el-button v-if="auth.can('posts:write')" link type="primary" @click="$router.push(`/articles/${row.id}/edit`)">编辑</el-button><a v-if="row.status==='published'" :href="`${webUrl.replace(/\/$/,'')}/posts/${row.id}`" target="_blank" rel="noopener noreferrer" class="table-link">查看</a><el-button v-if="auth.can('posts:delete')" link type="danger" @click="remove(row.id,row.title)">删除</el-button></template></el-table-column></el-table><el-pagination v-if="total>20" v-model:current-page="page" :total="total" :page-size="20" layout="total,prev,pager,next" class="table-pagination" @current-change="load"/></el-card></section></template>
