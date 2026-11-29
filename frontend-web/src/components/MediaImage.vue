<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {mediaUrl} from '../lib/query'
const props=defineProps<{assetId?:string|null;alt:string;avatar?:boolean;eager?:boolean}>()
const failed=ref(false),source=computed(()=>mediaUrl(props.assetId))
watch(source,()=>failed.value=false)
</script>
<template><img v-if="source&&!failed" :src="source" :alt="alt" :loading="eager?'eager':'lazy'" decoding="async" :class="avatar?'author-avatar':'cover-image'" @error="failed=true"/><span v-else-if="avatar" class="author-avatar avatar-placeholder" aria-hidden="true">{{alt.slice(0,1)||'作'}}</span><span v-else class="cover-fallback" aria-hidden="true"><span>THE QUIET JOURNAL</span></span></template>
