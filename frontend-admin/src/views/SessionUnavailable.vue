<script setup lang="ts">
import {useRoute,useRouter} from 'vue-router'
import {useAuthStore} from '../stores/auth'
import {safeRedirect} from '../lib/session'
const auth=useAuthStore(), route=useRoute(), router=useRouter()
</script>
<template><section class="empty" role="alert"><h1>暂时无法恢复会话</h1><p>{{auth.error||'服务暂不可用，请稍后重试。登录凭据已保留。'}}</p><el-button type="primary" @click="router.replace(safeRedirect(route.query.redirect))">重试</el-button></section></template>
