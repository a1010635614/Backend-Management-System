<script setup lang="ts">
import {onMounted} from 'vue'
import {useSiteStore} from '../stores/site'
import MarkdownBody from '../components/MarkdownBody.vue'
const site=useSiteStore();onMounted(()=>void site.load())
</script>
<template><section class="about-page"><header class="page-intro"><span class="eyebrow">A SMALL NOTE</span><h1>关于 {{site.config.site_title}}</h1><p>{{site.config.site_subtitle}}</p></header><div v-if="site.error" class="config-fallback"><p>暂时未能获取最新介绍，先在这里坐一会儿。</p><button class="button ghost" @click="site.load(true)">重新获取介绍</button></div><MarkdownBody v-if="site.config.about_markdown" :content="site.config.about_markdown"/><div v-else class="about-default"><h2>很高兴在这里遇见你</h2><p>这里收藏生活的细碎片段，也记录值得慢慢讲述的想法。愿每一篇文字，都能成为日后回看的风景。</p><RouterLink class="button ghost" to="/">从一篇故事开始</RouterLink></div></section></template>
