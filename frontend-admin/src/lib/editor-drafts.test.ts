import {afterEach,describe,expect,it,vi} from 'vitest'
import {draftKey,readDraft,removeDraft,writeDraft} from './editor-drafts'
import type {EditorDraft} from './editor-drafts'
const identifier='f7b273ca-25f4-47bf-b1b7-010781746c61'
const draft=():EditorDraft=>({version:1,userId:1,postId:'new',savedAt:Date.now(),baseUpdatedAt:'',form:{title:'题',summary:'摘要',content:'正文',category_id:null,cover_asset_id:null,status:'draft'},assets:[{id:identifier,filename:'图',contentType:'image/png',size:12,url:'https://private.example/?secret=fixture'}],cover:null})
afterEach(()=>{localStorage.clear();vi.restoreAllMocks()})
describe('本地草稿边界',()=>{
  it('旧草稿缺失标签与置顶字段时沿用服务端值；新草稿校验并恢复',()=>{
    writeDraft(draft())
    expect(readDraft(1,'new',{tags:['中文'],is_pinned:true})?.form).toMatchObject({tags:['中文'],is_pinned:true})
    const current=draft();current.form.tags=[' ＶＵＥ ','vue'];current.form.is_pinned=false;writeDraft(current)
    expect(readDraft(1,'new')?.form).toMatchObject({tags:['vue'],is_pinned:false})
    current.form.tags=['字'.repeat(25)];writeDraft(current);expect(readDraft(1,'new')).toBeNull()
  })
  it('按用户和文章隔离，持久化不保留签名链接或登录凭据',()=>{
    localStorage.setItem('blog-token','fixture-token');writeDraft(draft())
    expect(readDraft(1,'new')?.form.title).toBe('题');expect(readDraft(2,'new')).toBeNull();expect(readDraft(1,'42')).toBeNull()
    expect(localStorage.getItem(draftKey(1,'new'))).not.toContain('secret=')
    removeDraft(1,'new');expect(localStorage.getItem('blog-token')).toBe('fixture-token')
  })
  it('损坏或跨用户伪造记录不加载',()=>{
    localStorage.setItem(draftKey(1,'new'),'{');expect(readDraft(1,'new')).toBeNull()
    localStorage.setItem(draftKey(1,'new'),JSON.stringify({...draft(),userId:2}));expect(readDraft(1,'new')).toBeNull()
  })
  it('容量异常交给调用方提示，不清空其他键',()=>{
    vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new DOMException('full','QuotaExceededError')})
    expect(()=>writeDraft(draft())).toThrow('full')
  })
})
