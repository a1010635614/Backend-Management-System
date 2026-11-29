<script setup lang="ts">
import {onMounted,reactive,ref} from 'vue'
import {ElInputNumber,ElMessage,ElMessageBox} from 'element-plus'
import {http,errorMessage} from '../lib/http'
import type {Category} from '../lib/types'
const items=ref<Category[]>([]),loading=ref(false),busy=ref(false),error=ref('')
const form=reactive({id:null as number|null,name:'',slug:'',sort_order:0})
const slugValid=()=>!form.slug.trim()||/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(form.slug.trim())
function edit(item?:Category){Object.assign(form,item?{id:item.id,name:item.name,slug:item.slug,sort_order:item.sort_order}:{id:null,name:'',slug:'',sort_order:0})}
async function load(){loading.value=true;try{const {data}=await http.get<Category[]>('/admin/categories');items.value=data;error.value=''}catch(failure){error.value=errorMessage(failure)}finally{loading.value=false}}
async function save(){
  if(busy.value)return
  if(!form.name.trim()||form.name.trim().length>40||!slugValid()){error.value='名称须为1–40字；标识仅允许小写英文、数字和连字符，也可留空';return}
  busy.value=true;error.value=''
  try{const body={name:form.name,slug:form.slug.trim()||null,sort_order:form.sort_order};if(form.id)await http.put(`/admin/categories/${form.id}`,body);else await http.post('/admin/categories',body);edit();await load();ElMessage.success('分类已保存')}
  catch(failure){error.value=errorMessage(failure)}finally{busy.value=false}
}
async function remove(item:Category){
  if(busy.value)return
  busy.value=true
  try{await ElMessageBox.confirm(`确定删除分类“${item.name}”？被文章引用的分类无法删除。`,'删除分类',{type:'warning',confirmButtonText:'删除',cancelButtonText:'取消'});await http.delete(`/admin/categories/${item.id}`);if(form.id===item.id)edit();await load()}
  catch(failure){if(failure!=='cancel'&&failure!=='close')error.value=errorMessage(failure)}finally{busy.value=false}
}
onMounted(()=>void load())
</script>
<template><section><div class="page-heading"><div><h1>分类管理</h1><p>统一管理文章分类及显示顺序。</p></div><el-button :disabled="busy" @click="edit()">新增分类</el-button></div><el-alert v-if="error" :title="error" type="error" :closable="false"/>
<el-card shadow="never"><el-form label-position="top" @submit.prevent="save"><el-form-item label="分类名称"><el-input v-model="form.name" aria-label="分类名称" maxlength="40" show-word-limit/></el-form-item><el-form-item label="英文标识（可留空）" :error="slugValid()?'':'仅允许小写英文、数字、连字符'"><el-input v-model="form.slug" aria-label="分类标识" maxlength="60" placeholder="留空自动生成 category-编号"/><p class="editor-help">支持中文分类名。标识可留空自动生成；手填仅使用小写英文、数字和连字符，category-数字 为自动标识保留。</p></el-form-item><el-form-item label="排序"><el-input-number v-model="form.sort_order" :min="-2147483648" :max="2147483647" :precision="0" aria-label="分类排序"/></el-form-item><el-button native-type="submit" type="primary" :loading="busy" :disabled="!slugValid()">{{form.id?'保存分类':'创建分类'}}</el-button><el-button :disabled="busy" @click="edit()">取消编辑</el-button></el-form></el-card>
<el-card shadow="never" class="settings-list"><el-table v-loading="loading" :data="items"><el-table-column prop="name" label="分类"/><el-table-column prop="slug" label="标识"/><el-table-column prop="sort_order" label="排序" width="80"/><el-table-column prop="count" label="文章数" width="90"/><el-table-column label="操作" width="150"><template #default="{row}"><el-button link :disabled="busy" @click="edit(row as Category)">编辑</el-button><el-button link type="danger" :disabled="busy" @click="remove(row as Category)">删除</el-button></template></el-table-column></el-table></el-card></section></template>
