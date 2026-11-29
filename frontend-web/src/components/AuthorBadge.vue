<script setup lang="ts">
import {computed} from 'vue'
import type {PublicAuthor} from '../lib/types'
import MediaImage from './MediaImage.vue'
const props=defineProps<{author?:PublicAuthor}>()
const name=computed(()=>props.author?.nickname||'纸间作者')
</script>
<template><span class="author-badge"><MediaImage :asset-id="author?.avatar_asset_id" :alt="name" avatar/><span>{{name}}</span></span></template>
