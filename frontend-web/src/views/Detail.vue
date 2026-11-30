<script setup lang="ts">
import {ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {ArrowLeft,Clock3,Eye} from '@lucide/vue'
import {http,errorMessage} from '../lib/http'
import {displayDate} from '../lib/query'
import {setArticleTitle} from '../lib/page-title'
import type {Post} from '../lib/types'
import MarkdownBody from '../components/MarkdownBody.vue'
import PostInteractions from '../components/PostInteractions.vue'
import AuthorBadge from '../components/AuthorBadge.vue'
import MediaImage from '../components/MediaImage.vue'
import LoadingSkeleton from '../components/LoadingSkeleton.vue'
const route=useRoute(),router=useRouter(),post=ref<Post|null>(null),error=ref(''),loading=ref(true),missing=ref(false),retry=ref(0)
watch([()=>route.params.id,retry],async([id],_,cleanup)=>{
  const controller=new AbortController();cleanup(()=>controller.abort());const path=route.path
  loading.value=true;post.value=null;error.value='';missing.value=false
  try{
    const {data}=await http.get<Post>(`/posts/${id}`,{signal:controller.signal})
    if(!controller.signal.aborted&&route.path===path){post.value=data;setArticleTitle(router,data.title,path);void http.post(`/posts/${id}/view`).catch(()=>{})}
  }catch(failure){if(!controller.signal.aborted&&route.path===path){error.value=errorMessage(failure);missing.value=!!(failure&&typeof failure==='object'&&'response' in failure&&(failure as any).response?.status===404);if(missing.value)setArticleTitle(router,'文章未找到',path)}}
  finally{if(!controller.signal.aborted)loading.value=false}
},{immediate:true})
</script>
<template><article class="reading reading-wide"><RouterLink to="/" class="back-link"><ArrowLeft :size="16"/> 返回文章列表</RouterLink><LoadingSkeleton v-if="loading" kind="article"/><div v-else-if="error" class="empty" role="alert"><h1>{{missing?'这篇文章暂未公开或已不存在':'暂时无法翻开这一页'}}</h1><p>{{error}}</p><button v-if="!missing" class="button" @click="retry++">重新加载文章</button><RouterLink v-else class="button" to="/">返回首页</RouterLink></div><template v-else-if="post"><div v-if="post.cover_asset_id" class="detail-cover"><MediaImage :asset-id="post.cover_asset_id" :alt="post.title+'封面'" eager/></div><header class="reading-head"><RouterLink v-if="post.category_slug" class="eyebrow" :to="{path:'/',query:{category_slug:post.category_slug}}">{{post.category}}</RouterLink><span v-else class="eyebrow">{{post.category}}</span><span v-if="post.is_pinned" class="pin-badge">置顶</span><h1>{{post.title}}</h1><div class="post-tags"><RouterLink v-for="tag in post.tags||[]" :key="tag.slug" :to="{path:'/',query:{tag:tag.slug}}"># {{tag.name}}</RouterLink></div><p>{{post.summary}}</p><div class="reading-meta"><AuthorBadge :author="post.author"/><time :datetime="post.createdAt">{{displayDate(post.createdAt)}}</time><span><Clock3 :size="15"/> {{post.reading_time_minutes??post.readMinutes}} 分钟阅读</span><span><Eye :size="15"/> {{post.views}}</span></div><p v-if="post.author?.bio" class="author-bio">{{post.author.bio}}</p></header><MarkdownBody :key="post.id" :content="post.content||''" :attachments="post.attachments" show-toc/><footer class="reading-end">— 感谢读到这里 —</footer><nav v-if="post.prev_post||post.next_post" class="neighbor-posts" aria-label="相邻文章"><RouterLink v-if="post.prev_post" :to="`/posts/${post.prev_post.id}`"><small>上一篇 · 较新文章</small><b>{{post.prev_post.title}}</b></RouterLink><RouterLink v-if="post.next_post" :to="`/posts/${post.next_post.id}`"><small>下一篇 · 较旧文章</small><b>{{post.next_post.title}}</b></RouterLink></nav><PostInteractions :key="post.id" :post-id="post.id" :likes-count="post.likes_count??0" @count="post.likes_count=$event"/></template></article></template>
