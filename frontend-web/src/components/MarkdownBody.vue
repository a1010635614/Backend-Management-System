<script setup lang="ts">
import {computed,nextTick,onBeforeUnmount,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import type {Attachment} from '../lib/types'
import {renderDocument} from '../lib/markdown'
import ArticleToc from './ArticleToc.vue'
import ImageLightbox from './ImageLightbox.vue'
const props=withDefaults(defineProps<{content:string;attachments?:Attachment[];showToc?:boolean}>(),{showToc:false})
const route=useRoute(),router=useRouter(),root=ref<HTMLElement>(),active=ref(''),copyStatus=ref(''),lightbox=ref<{src:string;alt:string}|null>(null)
const rendered=computed(()=>renderDocument(props.content,props.attachments))
let generation=0,observer:IntersectionObserver|undefined,frame=0,buttons=new WeakSet<Element>(),headings:HTMLElement[]=[]
const timers=new Map<Element,ReturnType<typeof setTimeout>>()
function clear(){observer?.disconnect();observer=undefined;for(const timer of timers.values())clearTimeout(timer);timers.clear();buttons=new WeakSet();lightbox.value=null;window.removeEventListener('scroll',onScroll);if(frame)cancelAnimationFrame(frame);frame=0}
function updateActive(){let current=headings[0]?.id||'';for(const heading of headings){if(heading.getBoundingClientRect().top<=160)current=heading.id;else break}active.value=current}
function onScroll(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;updateActive()})}
function scrollTo(id:string){const heading=document.getElementById(id);if(!heading||!root.value?.contains(heading))return
  const reduced=typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches
  heading.scrollIntoView?.({behavior:reduced?'auto':'smooth',block:'start'});heading.setAttribute('tabindex','-1');heading.focus({preventScroll:true});active.value=id
}
// Vue Router encodes hashes when writing the URL; pass the raw heading ID so
// Chinese anchors remain valid when the resulting link is shared or refreshed.
async function navigate(id:string){const hash='#'+id;if(route.hash===hash)scrollTo(id);else await router.replace({hash})}
async function scrollHash(){await nextTick();try{if(route.hash)scrollTo(decodeURIComponent(route.hash.slice(1)))}catch{/* Invalid URL fragments never become selectors. */}}
watch(()=>route.hash,()=>void scrollHash())
watch(()=>rendered.value.html,async()=>{
  const version=++generation;clear();await nextTick();if(version!==generation||!root.value)return
  for(const pre of root.value.querySelectorAll('pre')){
    const button=document.createElement('button');button.type='button';button.className='code-copy';button.textContent='复制';button.setAttribute('aria-label','复制代码')
    buttons.add(button);pre.append(button)
  }
  headings=Array.from(root.value.querySelectorAll<HTMLElement>('h2[id],h3[id]'));active.value=headings[0]?.id||''
  if(typeof IntersectionObserver!=='undefined'){observer=new IntersectionObserver(updateActive,{rootMargin:'-100px 0px -65% 0px'});for(const heading of headings)observer.observe(heading)}
  else window.addEventListener('scroll',onScroll,{passive:true})
  await scrollHash()
},{immediate:true,flush:'post'})
async function delegate(event:MouseEvent){
  if(!(event.target instanceof Element))return
  const button=event.target.closest('button.code-copy') as HTMLButtonElement|null
  if(button&&buttons.has(button)){
    const code=button.parentElement?.querySelector('code'),version=generation;if(!code)return
    try{if(!navigator.clipboard?.writeText)throw new Error('Clipboard unavailable');await navigator.clipboard.writeText(code.textContent||'');if(version!==generation||!root.value?.contains(button))return;button.textContent='已复制';copyStatus.value='代码已复制'}
    catch{if(version!==generation)return;button.textContent='复制失败';copyStatus.value='复制失败，请选择代码手动复制'}
    const previous=timers.get(button);if(previous)clearTimeout(previous)
    timers.set(button,setTimeout(()=>{if(root.value?.contains(button))button.textContent='复制';timers.delete(button)},2000));return
  }
  const image=event.target.closest('img') as HTMLImageElement|null
  if(image&&root.value?.contains(image)){
    const source=image.getAttribute('src');if(!source)return
    try{const url=new URL(source,location.href);if(!['http:','https:'].includes(url.protocol))return}catch{return}
    lightbox.value={src:source,alt:image.alt||'文章图片'}
  }
}
onBeforeUnmount(()=>{generation++;clear()})
</script>
<template><div class="markdown-layout" :class="{'with-toc':showToc&&rendered.toc.length}"><ArticleToc v-if="showToc" :items="rendered.toc" :active="active" @navigate="navigate"/><div ref="root" class="markdown-body" @click="delegate" v-html="rendered.html"></div><p class="sr-only" aria-live="polite">{{copyStatus}}</p><ImageLightbox v-if="lightbox" :src="lightbox.src" :alt="lightbox.alt" @close="lightbox=null"/></div></template>
