import asyncio
import json
from sqlalchemy import select, delete
from app.core.database import SessionLocal
from app.models import Comment, Post, User


async def article(client, identities, owner='editor', status='published'):
    response=await client.post('/api/admin/posts',headers=identities[owner]['headers'],json={'title':'互动文章','summary':'摘要','content':'正文','status':status})
    assert response.status_code==201,response.text
    return response.json()['id']


async def send(client, identifier, headers=None, clear=True, **values):
    if clear: await client.fixture_app.state.redis.flushdb()
    return await client.post(f'/api/posts/{identifier}/comments',headers=headers or {},json={'author_nickname':' 访客 ','author_email':'   ','content':' 评论正文 ',**values})


async def test_draft_and_missing_interactions_are_404_before_auth_rate_and_validation(client,identities):
    draft=await article(client,identities,status='draft')
    for identifier in (draft,99999):
        for path,method in [('comments','get'),('comments','post'),('like','post')]:
            response=await getattr(client,method)(f'/api/posts/{identifier}/{path}',headers={'Authorization':'Bearer broken'})
            assert response.status_code==404,response.text


async def test_guest_blank_email_trim_and_strict_public_privacy(client,identities):
    identifier=await article(client,identities)
    response=await send(client,identifier);assert response.status_code==201,response.text
    assert response.json()['status']=='pending' and set(response.json())=={'id','status','root_id'}
    cache=client.fixture_app.state.redis
    async with SessionLocal() as db:
        row=await db.get(Comment,response.json()['id']);assert row.author_email is None and row.author_nickname=='访客' and row.content=='评论正文'
        assert len(row.ip_hash)==64 and '127.0.0.1' not in row.ip_hash
    assert (await client.get(f'/api/posts/{identifier}/comments')).json()['comment_total']==0
    moderated=await client.patch('/api/admin/comments/'+str(response.json()['id']),headers=identities['editor']['headers'],json={'status':'approved'})
    assert moderated.status_code==200
    public=await client.get(f'/api/posts/{identifier}/comments')
    assert public.json()['comment_total']==public.json()['total']==1
    assert 'author_email' not in public.text and 'ip_hash' not in public.text and 'user_id' not in public.text
    for key in await cache.keys('*'): assert '127.0.0.1' not in key


async def test_authenticated_prefix_fallback_clipping_and_invalid_credentials(client,identities):
    identifier=await article(client,identities)
    async with SessionLocal() as db:
        user=await db.get(User,identities['editor']['id']);user.nickname=None;await db.commit()
    response=await send(client,identifier,headers=identities['editor']['headers'])
    assert response.json()['status']=='approved'
    value=(await client.get(f'/api/posts/{identifier}/comments')).json()['items'][0]
    assert value['author_nickname']=='editor' and '@' not in value['author_nickname']
    async with SessionLocal() as db:
        user=await db.get(User,identities['editor']['id']);user.nickname='昵称'*32;await db.commit()
    response=await send(client,identifier,headers=identities['editor']['headers'],content='新正文')
    async with SessionLocal() as db: assert len((await db.get(Comment,response.json()['id'])).author_nickname)==40
    for headers in ({'Authorization':'Bearer broken'},{'Authorization':'Basic abc'}):
        invalid=await send(client,identifier,headers=headers);assert invalid.status_code==401
    viewer=await send(client,identifier,headers=identities['viewer']['headers']);assert viewer.json()['status']=='pending'


async def test_two_levels_parent_privacy_root_moderation_and_delete_semantics(client,identities):
    identifier=await article(client,identities);headers=identities['editor']['headers']
    root=(await send(client,identifier,headers=headers)).json()['id']
    child=(await send(client,identifier,headers=headers,parent_id=root)).json()['id']
    reply=(await send(client,identifier,headers=headers,parent_id=child)).json()['id']
    listing=(await client.get(f'/api/posts/{identifier}/comments')).json()
    assert listing['total']==1 and listing['comment_total']==3
    assert [c['id'] for c in listing['items'][0]['replies']]==[child,reply]
    assert listing['items'][0]['replies'][1]['root_id']==root
    await client.patch(f'/api/admin/comments/{child}',headers=headers,json={'status':'rejected'})
    listing=(await client.get(f'/api/posts/{identifier}/comments')).json()
    assert listing['comment_total']==2 and listing['items'][0]['replies'][0]['reply_to'] is None
    await client.patch(f'/api/admin/comments/{root}',headers=headers,json={'status':'pending'})
    assert (await client.get(f'/api/posts/{identifier}/comments')).json()['comment_total']==0
    assert (await client.get(f'/api/posts/{identifier}/comments/{root}/replies')).status_code==404
    assert (await send(client,identifier,headers=headers,parent_id=reply)).status_code==400
    await client.patch(f'/api/admin/comments/{root}',headers=headers,json={'status':'approved'})
    assert (await client.delete(f'/api/admin/comments/{child}',headers=headers)).status_code==204
    async with SessionLocal() as db:
        row=await db.get(Comment,reply);assert row.parent_id is None and row.root_id==root
    assert (await client.delete(f'/api/admin/comments/{root}',headers=headers)).status_code==204
    async with SessionLocal() as db: assert (await db.scalars(select(Comment))).all()==[]


async def test_moderation_owner_filters_and_parent_cross_post_are_enforced(client,identities):
    identifier=await article(client,identities);other=await article(client,identities,'other')
    root=(await send(client,identifier,headers=identities['editor']['headers'],author_email='audit@example.com')).json()['id']
    assert (await send(client,other,parent_id=root)).status_code==400
    for method,kwargs in [('patch',{'json':{'status':'approved'}}),('delete',{})]:
        response=await getattr(client,method)(f'/api/admin/comments/{root}',headers=identities['other']['headers'],**kwargs)
        assert response.status_code==403
    assert (await client.get('/api/admin/comments',headers=identities['other']['headers'])).json()['total']==0
    own=await client.get('/api/admin/comments',headers=identities['editor']['headers'],params={'status':'approved','post_id':identifier,'q':'正文'})
    assert own.json()['items'][0]['author_email']=='audit@example.com' and 'ip_hash' not in own.text
    assert (await client.get('/api/admin/comments',headers=identities['viewer']['headers'])).status_code==403
    routes=(await client.get('/api/admin/routes',headers=identities['editor']['headers'])).json()
    assert len([r for r in routes if r['component']=='Comments'])==1


async def test_comment_lua_rate_duplicate_ttl_and_new_cookie_do_not_bypass_ip(client,identities):
    identifier=await article(client,identities)
    first=await send(client,identifier,clear=False);assert first.status_code==201
    client.cookies.clear()
    duplicate=await send(client,identifier,clear=False);assert duplicate.status_code==429 and int(duplicate.headers['retry-after'])>0
    for index in (1,2): assert (await send(client,identifier,clear=False,content=str(index))).status_code==201
    limited=await send(client,identifier,clear=False,content='fourth');assert limited.status_code==429
    cache=client.fixture_app.state.redis
    assert all([await cache.ttl(key)>0 for key in await cache.keys('*')])


async def test_comment_validation_and_pagination_boundaries(client,identities):
    identifier=await article(client,identities)
    for values in ({'author_nickname':' '},{'content':' '},{'content':'x'*2001},{'author_email':'bad'},{'root_id':1},{'status':'approved'},{'user_id':1}):
        assert (await send(client,identifier,**values)).status_code==422
    headers=identities['editor']['headers'];root=(await send(client,identifier,headers=headers)).json()['id']
    for index in range(3): await send(client,identifier,headers=headers,parent_id=root,content=str(index))
    values=(await client.get(f'/api/posts/{identifier}/comments/{root}/replies',params={'page_size':2,'page':2})).json()
    assert values['total']==3 and len(values['items'])==1
    assert (await client.get(f'/api/posts/{identifier}/comments',params={'page_size':51})).status_code==422


async def test_comment_parallel_duplicates_only_create_one_pending_row(client,identities):
    identifier=await article(client,identities)
    results=await asyncio.gather(*(send(client,identifier,clear=False) for _ in range(5)))
    assert [r.status_code for r in results].count(201)==1
    assert all(r.status_code in (201,429) for r in results)
