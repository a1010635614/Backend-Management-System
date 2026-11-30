<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import type {AnalyticsDay} from '../lib/types'
const props=defineProps<{daily:AnalyticsDay[]}>(),active=ref(0)
watch(()=>props.daily,()=>active.value=Math.max(0,props.daily.length-1),{immediate:true})
const width=600,height=220,left=44,right=16,top=20,bottom=36
const maximum=computed(()=>Math.max(4,Math.ceil(Math.max(0,...props.daily.flatMap(day=>[day.pv,day.uv]))/4)*4))
const x=(index:number)=>left+index/Math.max(1,props.daily.length-1)*(width-left-right)
const y=(amount:number)=>top+(1-amount/maximum.value)*(height-top-bottom)
const points=(key:'pv'|'uv')=>props.daily.map((day,index)=>`${x(index)},${y(day[key])}`).join(' ')
const selected=computed(()=>props.daily[active.value])
const ticks=computed(()=>props.daily.map((day,index)=>({day,index})).filter(item=>item.index===0||item.index===props.daily.length-1||item.index%Math.ceil(props.daily.length/5)===0))
function move(event:PointerEvent){const rect=(event.currentTarget as SVGElement).getBoundingClientRect();const local=(event.clientX-rect.left)/rect.width*width;active.value=Math.max(0,Math.min(props.daily.length-1,Math.round((local-left)/(width-left-right)*(props.daily.length-1))))}
</script>
<template><div class="traffic-trend"><p class="trend-legend"><span>━━ PV 浏览量</span><span>┄┄ UV 访客数</span><small>UTC</small></p>
<p v-if="!daily.some(day=>day.pv||day.uv)" class="trend-empty">该周期暂无访问记录，以下日期均为零。</p>
<svg :viewBox="`0 0 ${width} ${height}`" role="img" aria-label="PV和UV每日趋势折线图" @pointermove="move" @pointerdown="move">
  <g v-for="index in 5" :key="index"><line :x1="left" :x2="width-right" :y1="y((index-1)*maximum/4)" :y2="y((index-1)*maximum/4)" stroke="#dce4d7"/><text :x="left-7" :y="y((index-1)*maximum/4)+4" text-anchor="end">{{(index-1)*maximum/4}}</text></g>
  <text v-for="tick in ticks" :key="tick.day.day" :x="x(tick.index)" :y="height-12" text-anchor="middle">{{tick.day.day.slice(5)}}</text>
  <polyline :points="points('pv')" fill="none" stroke="#3d6846" stroke-width="2.5"/><polyline :points="points('uv')" fill="none" stroke="#937139" stroke-width="2.5" stroke-dasharray="6 4"/>
  <g v-if="selected"><line :x1="x(active)" :x2="x(active)" :y1="top" :y2="height-bottom" stroke="#909e89" stroke-dasharray="2 4"/><circle :cx="x(active)" :cy="y(selected.pv)" r="4" fill="#3d6846"/><circle :cx="x(active)" :cy="y(selected.uv)" r="4" fill="#937139"/></g>
</svg>
<label class="trend-date-control">查看日期<input v-model.number="active" type="range" min="0" :max="Math.max(0,daily.length-1)" aria-label="选择趋势日期"/></label>
<p v-if="selected" class="trend-tooltip" role="status">{{selected.day}} · PV {{selected.pv}} · UV {{selected.uv}}</p>
<details><summary>查看每日数据表</summary><div class="trend-table"><table><thead><tr><th>日期 UTC</th><th>PV</th><th>UV</th></tr></thead><tbody><tr v-for="day in daily" :key="day.day"><td>{{day.day}}</td><td>{{day.pv}}</td><td>{{day.uv}}</td></tr></tbody></table></div></details>
</div></template>
<style scoped>
.traffic-trend{width:100%;min-width:0}.traffic-trend svg{display:block;width:100%;height:auto;touch-action:pan-y}.traffic-trend text{font-size:11px;fill:#65715e}.trend-legend{display:flex;gap:18px;flex-wrap:wrap;font-size:12px}.trend-legend span:first-child{color:#3d6846}.trend-legend span:nth-child(2){color:#937139}.trend-date-control{display:flex;gap:12px;align-items:center;font-size:12px}.trend-date-control input{min-width:0;flex:1;accent-color:#4e6a50}.trend-tooltip{font-size:12px;overflow-wrap:anywhere}.trend-table{overflow:auto}.trend-table table{width:100%;text-align:left;font-size:12px;border-collapse:collapse}.trend-table td,.trend-table th{padding:7px;border-bottom:1px solid #e3e8df}.trend-empty{font-size:12px;color:#65715e}summary{font-size:12px;cursor:pointer}
</style>
