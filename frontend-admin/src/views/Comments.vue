<script setup lang="ts">
import {onBeforeUnmount,onMounted,ref} from 'vue'
import {ElMessageBox} from 'element-plus'
import {useRoute} from 'vue-router'
import {http,errorMessage} from '../lib/http'
interface Item {id:number;post_id:number;post_title:string;author_nickname:string;author_email:string|null;content:string;status:string;root_id:number|null;created_at:string}
const route=useRoute(),items=ref<Item[]>([]),status=ref(''),q=ref(''),page=ref(1),total=ref(0),loading=ref(false),busy=ref(false),error=ref(''),post=ref(route.query.post_id?String(route.query.post_id):'')
let revision=0;const controller=new AbortController()
async function load(next=1){const version=++revision;loading.value=true;error.value=''
 try{const {data}=await http.get('/admin/comments',{params:{status:status.value||undefined,q:q.value.trim()||undefined,post_id:post.value||undefined,page:next},signal:controller.signal});if(version!==revision)return;items.value=data.items;page.value=data.page;total.value=data.total}
 catch(failure){if(version===revision&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{if(version===revision)loading.value=false}}
async function act(item:Item,next:string){if(busy.value)return;busy.value=true;error.value=''
 try{await ElMessageBox.confirm(next==='delete'?(item.root_id?'确定删除这条回复？':'确定删除这条主评论及其全部回复？'):`确定将评论设为${next==='approved'?'已通过':next==='pending'?'待审核':'已驳回'}？`,'评论审核',{type:'warning',confirmButtonText:'确定',cancelButtonText:'取消'});
 if(controller.signal.aborted)return
 if(next==='delete')await http.delete(`/admin/comments/${item.id}`,{signal:controller.signal});else await http.patch(`/admin/comments/${item.id}`,{status:next},{signal:controller.signal});if(!controller.signal.aborted)await load(page.value)}
 catch(failure){if(failure!=='cancel'&&failure!=='close'&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{busy.value=false}}
onMounted(()=>void load());onBeforeUnmount(()=>{revision++;controller.abort()})
</script>
<template><section><div class="page-heading"><div><h1>评论审核</h1><p>编辑只能审核自己文章下的评论。主评论撤审会隐藏整条线程。</p></div></div><el-alert v-if="error" :title="error" type="error" :closable="false"/>
<form class="comment-review-filters" @submit.prevent="load()"><label>状态<select v-model="status" aria-label="审核状态"><option value="">全部</option><option value="pending">待审</option><option value="approved">已通过</option><option value="rejected">已驳回</option></select></label><label>文章编号<input v-model="post" aria-label="审核文章编号" type="number" min="1"/></label><label>关键词<input v-model="q" aria-label="审核关键词" maxlength="100"/></label><el-button native-type="submit" :disabled="busy||loading">筛选</el-button></form>
<p v-if="loading" role="status">加载中…</p><p v-if="!loading&&!items.length">暂无评论</p><el-card v-for="item in items" :key="item.id" shadow="never" class="settings-list"><h3>{{item.post_title}} · {{item.status}}</h3><p>{{item.author_nickname}} · {{item.author_email||'未填写邮箱'}}</p><p style="white-space:pre-wrap;overflow-wrap:anywhere">{{item.content}}</p><el-button :disabled="busy" @click="act(item,'approved')">通过</el-button><el-button :disabled="busy" @click="act(item,'rejected')">驳回</el-button><el-button :disabled="busy" @click="act(item,'pending')">设为待审</el-button><el-button type="danger" :disabled="busy" @click="act(item,'delete')">删除</el-button></el-card>
<div class="pagination"><el-button :disabled="page<=1||loading||busy" @click="load(page-1)">上一页</el-button><span>{{page}} / {{Math.max(1,Math.ceil(total/20))}}</span><el-button :disabled="page*20>=total||loading||busy" @click="load(page+1)">下一页</el-button></div></section></template>
