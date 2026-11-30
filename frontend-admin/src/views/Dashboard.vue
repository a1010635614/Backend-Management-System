<script setup lang="ts">
import {onBeforeUnmount,onMounted,ref} from 'vue'
import {Refresh,View,User,Document,EditPen} from '@element-plus/icons-vue'
import {http,errorMessage} from '../lib/http'
import TrafficTrend from '../components/TrafficTrend.vue'
import type {AnalyticsTrends} from '../lib/types'
type Summary={pv:number;uv:number;posts:Record<string,number>;timezone:string;daily:{day:string;pv:number;uv:number}[]}
const data=ref<Summary|null>(null),summaryLoading=ref(true),summaryError=ref('')
const trend=ref<AnalyticsTrends|null>(null),days=ref<7|30>(7),loading=ref(false),error=ref('')
let revision=0,summaryRevision=0,active=true,controller:AbortController|undefined
const lifetime=new AbortController()
async function loadSummary(){const version=++summaryRevision;summaryLoading.value=true;summaryError.value='';try{const response=await http.get<Summary>('/analytics/summary',{signal:lifetime.signal});if(active&&version===summaryRevision)data.value=response.data}catch(failure){if(active&&version===summaryRevision)summaryError.value=errorMessage(failure)}finally{if(active&&version===summaryRevision)summaryLoading.value=false}}
async function loadTrends(range:7|30=days.value){days.value=range;controller?.abort();controller=new AbortController();const version=++revision;loading.value=true;error.value='';trend.value=null
 try{const {data}=await http.get<AnalyticsTrends>('/analytics/trends',{signal:controller.signal,params:{days:range}});if(active&&version===revision)trend.value=data}
 catch(failure){if(active&&version===revision)error.value=errorMessage(failure)}finally{if(active&&version===revision)loading.value=false}}
function refresh(){void loadSummary();void loadTrends()}
onMounted(refresh);onBeforeUnmount(()=>{active=false;revision++;summaryRevision++;controller?.abort();lifetime.abort()})
</script>
<template><section><div class="page-heading"><div><p class="section-kicker">OVERVIEW</p><h1>把今天，写成新的开始。</h1><p>第一方匿名统计，仅记录同意统计后的访问。</p></div><el-button :icon="Refresh" @click="refresh">刷新数据</el-button></div>
<el-alert v-if="summaryError" :title="summaryError" type="error" :closable="false"/><div v-loading="summaryLoading" class="metric-grid"><el-card shadow="never"><div class="metric-top"><span>今日浏览 PV</span><el-icon><View/></el-icon></div><b>{{data?.pv??'—'}}</b><small>UTC 自然日</small></el-card><el-card shadow="never"><div class="metric-top"><span>今日访客 UV</span><el-icon><User/></el-icon></div><b>{{data?.uv??'—'}}</b><small>匿名访客标识去重</small></el-card><el-card shadow="never"><div class="metric-top"><span>已发布文章</span><el-icon><Document/></el-icon></div><b>{{data?.posts.published??'—'}}</b></el-card><el-card shadow="never"><div class="metric-top"><span>待完成草稿</span><el-icon><EditPen/></el-icon></div><b>{{data?.posts.draft??'—'}}</b></el-card></div>
<el-card shadow="never" class="analytics-panel"><template #header><div class="card-heading"><span>最近 {{days}} 天趋势 · UTC</span><div class="analytics-range"><el-button :aria-pressed="days===7" @click="loadTrends(7)">7天</el-button><el-button :aria-pressed="days===30" @click="loadTrends(30)">30天</el-button></div></div></template>
<p v-if="loading" role="status">正在加载趋势…</p><div v-else-if="error" role="alert"><p>{{error}}</p><el-button @click="loadTrends()">重试趋势</el-button></div><template v-else-if="trend"><p class="period-metrics">周期 PV <b>{{trend.summary.pv}}</b> · 周期 UV <b>{{trend.summary.uv}}</b><small> {{trend.start_date}} — {{trend.end_date}}，UV按整个周期去重。</small></p><TrafficTrend :daily="trend.daily"/></template></el-card>
<div v-if="trend&&!loading&&!error" class="analytics-tables"><el-card shadow="never"><template #header>Top 10 热门文章</template><ol v-if="trend.top_posts.length" class="analytics-ranking"><li v-for="item in trend.top_posts" :key="item.id"><span>{{item.title}}</span><b>{{item.pv}} 次</b></li></ol><p v-else>该周期暂无公开文章访问。</p></el-card><el-card shadow="never"><template #header>来源分布</template><ul v-if="trend.referrers.length" class="analytics-ranking"><li v-for="item in trend.referrers" :key="item.source"><span>{{item.source}}</span><b>{{item.pv}} 次</b></li></ul><p v-else>该周期暂无来源数据。</p></el-card></div>
</section></template>
