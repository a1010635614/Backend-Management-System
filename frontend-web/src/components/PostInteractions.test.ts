import {afterEach,expect,it,vi} from 'vitest'
import {defaultResponse,mountRoute,settle} from '../test/page-fixture'
let page:Awaited<ReturnType<typeof mountRoute>>|undefined
afterEach(async()=>{await page?.dispose();page=undefined;vi.restoreAllMocks()})
const payload='<script>alert(1)</script><img src=x onerror=alert(1)>javascript:alert(1)'
const row={id:1,root_id:null,parent_id:null,author_nickname:payload,content:payload+'\n换行',created_at:'2026-01-01T00:00:00Z',reply_to:null}
it('评论与二级@回复均以纯文本呈现，显示审核计数且不生成活动节点',async()=>{
 page=await mountRoute('/posts/42',config=>config.url==='/posts/42/comments'?{items:[{...row,replies:[{...row,id:2,root_id:1,parent_id:1,reply_to:{id:1,author_nickname:payload}}],reply_total:1}],total:1,comment_total:2}:defaultResponse(config))
 await vi.waitFor(()=>expect(document.querySelector('.comment')?.textContent).toContain(payload))
 expect(document.querySelector('.post-interactions script,.post-interactions img,.post-interactions [onerror],.post-interactions a[href^="javascript:"]')).toBeNull()
 expect(document.querySelector('.reply-to')?.textContent).toContain('@'+payload)
 expect(document.querySelector('.post-interactions h2')?.textContent).toContain('2')
 ;(document.querySelector('.comment button') as HTMLButtonElement).click();await settle();expect(document.querySelector('.comment-form p')?.textContent).toContain('回复 @')
})
it('点赞防连点，重复点赞使用温和反馈而非错误',async()=>{
 let finish:(v:unknown)=>void=()=>{};let calls=0
 page=await mountRoute('/posts/42',config=>{if(config.url==='/posts/42/like'){calls++;return new Promise(resolve=>{finish=resolve})}return defaultResponse(config)})
 const button=document.querySelector('.like-button') as HTMLButtonElement;button.click();button.click();await vi.waitFor(()=>expect(calls).toBe(1));await settle();expect(button.disabled).toBe(true)
 finish({likes_count:9,liked:true,already_liked:true});await vi.waitFor(()=>expect(button.textContent).toContain('9'));expect(document.querySelector('.post-interactions [role=status]')?.textContent).toContain('已经点过赞')
})
it('提交pending提示待审核，空邮箱发null，不把待审记录加入公开列表',async()=>{
 const calls:any[]=[]
 page=await mountRoute('/posts/42',config=>{if(config.url==='/posts/42/comments'&&config.method==='post'){calls.push(JSON.parse(config.data));return {id:3,status:'pending'}}return defaultResponse(config)})
 for(const [name,value] of [['评论昵称','访客'],['评论正文','正常评论']]){const input=document.querySelector(`[aria-label="${name}"]`) as HTMLInputElement;input.value=value!;input.dispatchEvent(new Event('input',{bubbles:true}))}
 document.querySelector('.comment-form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));await vi.waitFor(()=>expect(calls).toHaveLength(1));expect(calls[0].author_email).toBeNull();await vi.waitFor(()=>expect(document.body.textContent).toContain('审核通过后展示'));expect(document.querySelector('.comment')).toBeNull()
})
it('评论503保留正文和本地token，离开文章不让迟到互动写入下一篇',async()=>{
 const {responseError}=await import('../test/page-fixture')
 page=await mountRoute('/posts/42',config=>config.method==='post'&&config.url==='/posts/42/comments'?responseError(config,503):defaultResponse(config))
 localStorage.setItem('blog-token','still-valid')
 for(const [name,value] of [['评论昵称','访客'],['评论正文','不要丢失的正文']]){const input=document.querySelector(`[aria-label="${name}"]`) as HTMLInputElement;input.value=value!;input.dispatchEvent(new Event('input',{bubbles:true}))}
 document.querySelector('.comment-form')!.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));await vi.waitFor(()=>expect(document.querySelector('.post-interactions [role=alert]')).not.toBeNull())
 expect((document.querySelector('[aria-label="评论正文"]') as HTMLTextAreaElement).value).toBe('不要丢失的正文');expect(localStorage.getItem('blog-token')).toBe('still-valid')
 await page.router.push('/posts/43');await settle();expect((document.querySelector('[aria-label="评论正文"]') as HTMLTextAreaElement).value).toBe('')
})
