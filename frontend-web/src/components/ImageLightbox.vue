<script setup lang="ts">
import {nextTick,onBeforeUnmount,onMounted,ref} from 'vue'
defineProps<{src:string;alt:string}>();const emit=defineEmits<{close:[]}>()
const close=ref<HTMLButtonElement>(),previous=document.activeElement as HTMLElement|null,overflow=document.body.style.overflow
function keydown(event:KeyboardEvent){if(event.key==='Escape'){event.preventDefault();emit('close')}else if(event.key==='Tab'){event.preventDefault();close.value?.focus()}}
onMounted(()=>{document.body.style.overflow='hidden';document.addEventListener('keydown',keydown);void nextTick(()=>close.value?.focus())})
onBeforeUnmount(()=>{document.body.style.overflow=overflow;document.removeEventListener('keydown',keydown);if(previous?.isConnected)previous.focus()})
</script>
<template><Teleport to="body"><div class="lightbox" role="dialog" aria-modal="true" aria-label="图片放大预览" @click.self="$emit('close')"><button ref="close" class="lightbox-close" aria-label="关闭图片预览" @click="$emit('close')">关闭 ×</button><img :src="src" :alt="alt"/><p>{{alt}}</p></div></Teleport></template>
