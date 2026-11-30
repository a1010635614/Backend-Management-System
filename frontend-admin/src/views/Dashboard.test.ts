import {afterEach,expect,it,vi} from 'vitest'
import Dashboard from './Dashboard.vue'
import {mountPage,clickText} from '../lib/page-fixture'
let page:Awaited<ReturnType<typeof mountPage>>|undefined
const trend=(days:number)=>({days,timezone:'UTC',start_date:'2026-11-01',end_date:'2026-11-30',summary:{pv:days,uv:2},daily:Array.from({length:days},(_,i)=>({day:`2026-11-${String(i+1).padStart(2,'0')}`,pv:i,uv:1})),top_posts:[{id:1,title:'公开标题',pv:8}],referrers:[{source:'example.com',pv:8}]})
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
it('7/30切换保留最新结果，迟到响应不能改写图表或周期指标',async()=>{
  let first!:(value:unknown)=>void
  page=await mountPage(Dashboard,config=>config.url==='/analytics/summary'?{pv:3,uv:2,posts:{published:1,draft:1},daily:[]}:config.params.days===7?new Promise(resolve=>first=resolve):trend(30),'/page')
  clickText('30天');await vi.waitFor(()=>expect(document.querySelectorAll('.trend-table tbody tr')).toHaveLength(30))
  first(trend(7));await vi.waitFor(()=>expect(document.querySelector('.period-metrics')?.textContent).toContain('周期 PV 30'))
  expect(document.querySelectorAll('.trend-table tbody tr')).toHaveLength(30);expect(document.body.textContent).toContain('公开标题')
})
it('趋势失败独立重试，不隐藏今日概览',async()=>{
  let fail=true
  page=await mountPage(Dashboard,config=>{if(config.url==='/analytics/summary')return {pv:3,uv:2,posts:{},daily:[]};if(fail)throw new Error('趋势不可用');return {...trend(7),top_posts:[],referrers:[]}},'/page')
  await vi.waitFor(()=>expect(document.body.textContent).toContain('趋势不可用'));expect(document.body.textContent).toContain('今日浏览 PV')
  fail=false;clickText('重试趋势');await vi.waitFor(()=>expect(document.body.textContent).toContain('该周期暂无来源数据'))
})
