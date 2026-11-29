<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
import {http,errorMessage} from '../lib/http'
import {displayDate,displayYear} from '../lib/query'
import type {ArchivePost} from '../lib/types'
import LoadingSkeleton from '../components/LoadingSkeleton.vue'
const posts=ref<ArchivePost[]>([]),loading=ref(true),error=ref('')
let controller:AbortController|undefined,revision=0
const groups=computed(()=>{const map=new Map<string,ArchivePost[]>();for(const post of posts.value){const year=displayYear(post.created_at);if(!map.has(year))map.set(year,[]);map.get(year)!.push(post)}return Array.from(map,([year,items])=>({year,items}))})
async function load(){controller?.abort();controller=new AbortController();const request=++revision;loading.value=true;error.value=''
  try{const {data}=await http.get<ArchivePost[]>('/posts/archive',{signal:controller.signal});if(request===revision)posts.value=data}
  catch(failure){if(request===revision)error.value=errorMessage(failure)}finally{if(request===revision)loading.value=false}}
onMounted(()=>void load());onBeforeUnmount(()=>{revision++;controller?.abort()})
</script>
<template><section class="archive-page"><header class="page-intro"><span class="eyebrow">THE ARCHIVE</span><h1>时间留下的故事</h1><p>沿着时间，重新翻阅那些日常与远方。</p></header><LoadingSkeleton v-if="loading" kind="archive"/><div v-else-if="error" class="empty" role="alert"><p>{{error}}</p><button class="button" @click="load">重新加载归档</button></div><div v-else-if="!posts.length" class="empty"><h2>故事正在酝酿</h2><p>第一篇公开文章，会成为时间线的起点。</p><RouterLink class="button ghost" to="/">返回首页</RouterLink></div><section v-for="group in groups" v-else :key="group.year" class="archive-year"><h2>{{group.year}}</h2><ol><li v-for="post in group.items" :key="post.id"><time :datetime="post.created_at">{{displayDate(post.created_at)}}</time><RouterLink class="archive-title" :to="`/posts/${post.id}`">{{post.title}}</RouterLink><RouterLink v-if="post.category_slug" class="archive-category" :to="{path:'/',query:{category_slug:post.category_slug}}">{{post.category}}</RouterLink><span v-else class="archive-category">{{post.category}}</span></li></ol></section></section></template>
