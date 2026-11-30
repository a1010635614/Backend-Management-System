<script setup lang="ts">
import {computed,onBeforeUnmount,reactive,ref,watch} from 'vue'
import {http,errorMessage} from '../lib/http'
import {useAuthStore} from '../stores/auth'
interface Comment {id:number;author_nickname:string;content:string;created_at:string;reply_to:{id:number;author_nickname:string}|null;replies?:Comment[];reply_total?:number}
interface ThreadPage {items:Comment[];total:number;comment_total:number;page:number;pageSize:number}
const props=defineProps<{postId:number;likesCount:number}>(),emit=defineEmits<{count:[value:number]}>()
const auth=useAuthStore(),count=ref(0),liked=ref(false),liking=ref(false),sending=ref(false),loading=ref(false),error=ref(''),message=ref('')
const threads=ref<Comment[]>([]),page=ref(1),total=ref(0),commentTotal=ref(0),reply=ref<Comment|null>(null),replyBusy=ref<number|null>(null)
const form=reactive({author_nickname:'',author_email:'',content:''}),logged=computed(()=>!!auth.user&&['admin','editor'].includes(auth.user.role))
let revision=0,controller=new AbortController()
async function load(next=1){const version=revision;loading.value=true;error.value=''
 try{const {data}=await http.get<ThreadPage>(`/posts/${props.postId}/comments`,{params:{page:next},signal:controller.signal});if(version!==revision)return;threads.value=data.items;page.value=data.page;total.value=data.total;commentTotal.value=data.comment_total}
 catch(failure){if(version===revision&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{if(version===revision)loading.value=false}}
watch(()=>props.postId,()=>{revision++;controller.abort();controller=new AbortController();count.value=props.likesCount;liked.value=false;liking.value=false;sending.value=false;replyBusy.value=null;threads.value=[];total.value=commentTotal.value=0;reply.value=null;Object.assign(form,{author_nickname:'',author_email:'',content:''});message.value='';void load()},{immediate:true})
async function like(){if(liking.value||liked.value)return;const version=revision;liking.value=true;error.value=''
 try{const {data}=await http.post(`/posts/${props.postId}/like`,null,{signal:controller.signal});if(version!==revision)return;count.value=data.likes_count;liked.value=data.liked;emit('count',count.value);message.value=data.already_liked?'你已经点过赞了，谢谢支持。':'谢谢你的喜欢！'}
 catch(failure){if(version===revision&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{if(version===revision)liking.value=false}}
async function submit(){if(sending.value)return;if(!form.content.trim()||(!logged.value&&!form.author_nickname.trim())){error.value='请填写昵称和评论正文';return}
 const version=revision;sending.value=true;error.value='';message.value=''
 try{const {data}=await http.post(`/posts/${props.postId}/comments`,{author_nickname:form.author_nickname.trim()||null,author_email:form.author_email.trim()||null,content:form.content,parent_id:reply.value?.id||null},{signal:controller.signal});if(version!==revision)return
 message.value=data.status==='approved'?'评论已发布':'评论已提交，审核通过后展示';form.content='';reply.value=null;if(data.status==='approved')await load()}
 catch(failure){if(version===revision&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{if(version===revision)sending.value=false}}
async function more(root:Comment){if(replyBusy.value!==null)return;const version=revision;replyBusy.value=root.id
 try{const next=Math.floor((root.replies?.length||0)/20)+1;const {data}=await http.get(`/posts/${props.postId}/comments/${root.id}/replies`,{params:{page:next},signal:controller.signal});if(version===revision){const seen=new Set(root.replies?.map(c=>c.id));root.replies=[...(root.replies||[]),...data.items.filter((c:Comment)=>!seen.has(c.id))];root.reply_total=data.total}}
 catch(failure){if(version===revision&&!controller.signal.aborted)error.value=errorMessage(failure)}finally{if(version===revision)replyBusy.value=null}}
onBeforeUnmount(()=>{revision++;controller.abort()})
</script>
<template><section class="post-interactions" aria-label="文章互动"><button class="button like-button" :disabled="liking||liked" :aria-busy="liking" @click="like">{{liking?'点赞中…':liked?'已喜欢':'喜欢这篇文章'}} · {{count}}</button>
<h2>评论 <small>{{commentTotal}}</small></h2><p v-if="error" role="alert">{{error}}</p><p v-if="message" role="status">{{message}}</p>
<p v-if="loading" role="status">正在加载评论…</p><button v-if="error" class="button ghost" @click="load(page)">重试评论</button><p v-if="!loading&&!error&&!threads.length">还没有公开评论，写下第一条想法吧。</p>
<ol class="comment-threads"><li v-for="root in threads" :key="root.id"><article class="comment"><strong>{{root.author_nickname}}</strong><time>{{new Date(root.created_at).toLocaleDateString('zh-CN')}}</time><p>{{root.content}}</p><button @click="reply=root">回复</button></article>
<ol class="comment-replies"><li v-for="child in root.replies" :key="child.id"><article class="comment"><strong>{{child.author_nickname}}</strong><span v-if="child.reply_to" class="reply-to"> 回复 @{{child.reply_to.author_nickname}}</span><p>{{child.content}}</p><button @click="reply=child">回复</button></article></li></ol>
<button v-if="(root.replies?.length||0)<(root.reply_total||0)" :disabled="replyBusy!==null" @click="more(root)">加载更多回复</button></li></ol>
<nav v-if="total>20" class="pagination" aria-label="评论分页"><button :disabled="page<=1||loading" @click="load(page-1)">上一页</button><span>{{page}} / {{Math.ceil(total/20)}}</span><button :disabled="page*20>=total||loading" @click="load(page+1)">下一页</button></nav>
<form class="comment-form" @submit.prevent="submit"><p v-if="reply">回复 @{{reply.author_nickname}} <button type="button" @click="reply=null">取消回复</button></p>
<p v-if="logged">以账号昵称发表评论，提交后直接发布。</p><label v-else>昵称<input v-model="form.author_nickname" aria-label="评论昵称" maxlength="40" required/></label>
<label>邮箱（可选，仅审核人员可见）<input v-model="form.author_email" aria-label="评论邮箱" type="email" maxlength="255"/></label>
<label>评论<textarea v-model="form.content" aria-label="评论正文" maxlength="2000" rows="5" required/></label><button class="button" :disabled="sending" :aria-busy="sending">{{sending?'提交中…':'提交评论'}}</button></form></section></template>
