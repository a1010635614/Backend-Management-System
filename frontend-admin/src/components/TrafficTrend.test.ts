import {afterEach,expect,it} from 'vitest'
import {createApp,h,nextTick} from 'vue'
import TrafficTrend from './TrafficTrend.vue'
let dispose:(()=>void)|undefined
afterEach(()=>{dispose?.();document.body.innerHTML=''})
it('双指标SVG、零值和键盘日期选择，不创建HTML提示',async()=>{
  const node=document.createElement('div');document.body.append(node)
  const app=createApp({render:()=>h(TrafficTrend,{daily:[{day:'2026-11-29',pv:0,uv:0},{day:'2026-11-30',pv:8,uv:3}]})});app.mount(node);dispose=()=>app.unmount()
  expect(node.querySelectorAll('polyline')).toHaveLength(2)
  expect(node.textContent).toContain('2026-11-30 · PV 8 · UV 3')
  const input=node.querySelector('input')!;input.value='0';input.dispatchEvent(new Event('input',{bubbles:true}));await nextTick()
  expect(node.textContent).toContain('2026-11-29 · PV 0 · UV 0');expect(node.querySelector('polyline')?.getAttribute('points')).not.toContain('NaN')
  expect(node.querySelectorAll('script,[onclick]')).toHaveLength(0)
})
