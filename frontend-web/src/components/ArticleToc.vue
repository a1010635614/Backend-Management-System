<script setup lang="ts">
import type {TocItem} from '../lib/types'
defineProps<{items:TocItem[];active:string}>()
defineEmits<{navigate:[id:string]}>()
</script>
<template><aside v-if="items.length" class="article-toc"><nav class="desktop-toc" aria-label="文章目录"><p class="toc-title">本页目录</p><ol><li v-for="item in items" :key="item.id" :class="{'toc-subheading':item.level===3}"><a :href="'#'+encodeURIComponent(item.id)" :aria-current="active===item.id?'location':undefined" @click.prevent="$emit('navigate',item.id)">{{item.text}}</a></li></ol></nav><details class="mobile-toc"><summary>本页目录</summary><nav aria-label="移动端文章目录"><ol><li v-for="item in items" :key="item.id" :class="{'toc-subheading':item.level===3}"><a :href="'#'+encodeURIComponent(item.id)" :aria-current="active===item.id?'location':undefined" @click.prevent="$emit('navigate',item.id)">{{item.text}}</a></li></ol></nav></details></aside></template>
