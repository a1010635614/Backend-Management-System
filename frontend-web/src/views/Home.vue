<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowDown, ArrowUpRight, Clock3, Eye, Search, Sparkles } from '@lucide/vue'
import { useArticleStore } from '../stores/articles'
import {useSiteStore} from '../stores/site'
import {articleQuery,displayDate} from '../lib/query'
import AuthorBadge from '../components/AuthorBadge.vue'
import MediaImage from '../components/MediaImage.vue'
import LoadingSkeleton from '../components/LoadingSkeleton.vue'
const store = useArticleStore(), route = useRoute(), router = useRouter()
const site=useSiteStore(),selection=computed(()=>articleQuery(route.query))
const query = ref(selection.value.q)
const page = computed(() => selection.value.page)
const pages = computed(() => Math.max(1, Math.ceil(store.total / 9)))
watch([()=>selection.value.page,()=>selection.value.q,()=>selection.value.category,()=>selection.value.category_slug,()=>selection.value.tag],()=>{query.value=selection.value.q;void reload()},{immediate:true})
onMounted(() => {void store.loadCategories();void store.loadTags()})
function reload(){const value=selection.value;return store.load(value.page,value.q,value.category,value.category_slug,value.tag)}
function filter(next:Record<string,string|number>){
  const params={...route.query,...next};const number=typeof next.page==='number'?next.page:1
  if(number>1)params.page=String(number);else delete params.page
  if('category_slug' in next)delete params.category
  if('category' in next)delete params.category_slug
  for(const key of ['q','category','category_slug','tag'])if(typeof params[key]==='string'&&!String(params[key]).trim())delete params[key]
  void router.push({path:'/',query:params,hash:'#articles'})
}
</script>
<template>
  <section class="hero"><div class="hero-copy"><span class="eyebrow"><Sparkles :size="14"/> {{site.config.site_subtitle}}</span><h1>写给日常，<br/><em>也写给远方。</em></h1><p>收藏生活的细碎片段，<br/>记录那些值得慢慢讲述的故事。</p><a class="hero-link" href="#articles">开始阅读 <ArrowDown :size="16"/></a></div><div class="paper-art" aria-hidden="true"><div class="paper-back"></div><div class="paper-front"><span class="paper-label">THE QUIET JOURNAL</span><div class="sun"></div><div class="mountains"><i></i><i></i><i></i></div><p>在寻常的日子里，<br/>看见一些不寻常。</p><span class="paper-number">NOTES / 01</span></div><span class="art-star">✳</span></div><div class="hero-bottom"><span>SCROLL TO EXPLORE</span><span class="line"></span><span>A PLACE FOR WORDS</span></div></section>
  <section id="articles" class="articles"><div class="section-head"><div><span class="eyebrow">THE JOURNAL</span><h2>最近的文章 <small>{{store.total.toString().padStart(2, '0')}}</small></h2></div><form class="search-form" @submit.prevent="filter({q:query})"><label class="sr-only" for="search">搜索文章</label><input id="search" v-model="query" placeholder="找一篇文章…" maxlength="100"/><button aria-label="搜索"><Search :size="18"/></button></form></div>
  <p v-if="store.categoryError" class="category-warning">{{store.categoryError}} <button @click="store.loadCategories()">重试分类</button></p>
  <div class="categories"><button :class="{selected:!selection.category&&!selection.category_slug}" @click="filter({category_slug:''})">全部</button><button v-for="item in store.categories" :key="item.id||item.name" :class="{selected:selection.category_slug?selection.category_slug===item.slug:selection.category===item.name}" @click="filter(item.slug?{category_slug:item.slug}:{category:item.name})">{{item.name}} <span>{{item.count}}</span></button></div>
  <p v-if="store.tagError" class="category-warning">{{store.tagError}} <button @click="store.loadTags()">重试标签</button></p>
  <nav class="tag-cloud" aria-label="热门标签"><button :class="{selected:!selection.tag}" @click="filter({tag:''})">全部标签</button><button v-for="tag in store.tags" :key="tag.slug" :class="{selected:selection.tag===tag.slug}" @click="filter({tag:tag.slug})"># {{tag.name}} <span>{{tag.count}}</span></button><span v-if="selection.tag&&!store.tags.some(tag=>tag.slug===selection.tag)">当前标签无公开文章 <button @click="filter({tag:''})">清除标签</button></span></nav>
  <LoadingSkeleton v-if="store.loading" kind="cards"/><div v-else-if="store.error" class="empty" role="alert"><p>{{store.error}}</p><button class="button" @click="reload()">重新加载</button></div><div v-else-if="!store.posts.length" class="empty"><h3>这一页，等故事开始。</h3><p>{{selection.q||selection.category||selection.category_slug||selection.tag?'换一个关键词、分类或标签试试。':'暂时还没有公开文章，欢迎过些时候再来。'}}</p><button v-if="page>1" class="button ghost" @click="filter({page:1})">返回第一页</button></div>
  <div v-else class="post-grid"><article v-for="(post,index) in store.posts" :key="post.id" class="post-card"><RouterLink :to="`/posts/${post.id}`" class="post-art" :class="[`pattern-${index%3}`,{'has-cover':!!post.cover_asset_id}]" :aria-label="post.title"><MediaImage :asset-id="post.cover_asset_id" :alt="post.title+'封面'"/><span class="card-category">{{post.category}}</span><ArrowUpRight :size="22"/></RouterLink><div class="post-meta"><span>{{post.category}}</span><time :datetime="post.createdAt">{{displayDate(post.createdAt)}}</time></div><span v-if="post.is_pinned" class="pin-badge">置顶</span><h3><RouterLink :to="`/posts/${post.id}`">{{post.title}}</RouterLink></h3><p>{{post.summary}}</p><div class="post-tags"><RouterLink v-for="tag in post.tags||[]" :key="tag.slug" :to="{path:'/',query:{tag:tag.slug}}"># {{tag.name}}</RouterLink></div><div class="post-author-line"><AuthorBadge :author="post.author"/></div><div class="post-foot"><span><Clock3 :size="14"/> {{post.reading_time_minutes??post.readMinutes}} 分钟阅读</span><span><Eye :size="14"/> {{post.views}}</span></div></article></div>
  <nav v-if="pages>1" class="pagination" aria-label="文章分页"><button class="button ghost" :disabled="page<=1" @click="filter({page:page-1})">上一页</button><span>{{page}} / {{pages}}</span><button class="button ghost" :disabled="page>=pages" @click="filter({page:page+1})">下一页</button></nav></section>
  <section id="about" class="note"><span class="eyebrow">A SMALL NOTE</span><p>把日子写成<br/>值得回看的句子。</p><span>这里是纸间，很高兴遇见你。</span></section>
</template>
