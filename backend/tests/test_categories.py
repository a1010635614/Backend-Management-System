import asyncio
from sqlalchemy import select
from app.core.database import SessionLocal
from app.models import Post


async def category(client, actor, name='中文分类', **extra):
    response = await client.post('/api/admin/categories', headers=actor['headers'], json={'name': name, **extra})
    assert response.status_code == 201, response.text
    return response.json()


async def test_category_roles_auto_slug_conflicts_and_stable_identifier(client, identities):
    admin, editor = identities['admin'], identities['editor']
    created = await category(client, admin, name=' 中文分类 ', slug=' ')
    assert created['name'] == '中文分类' and created['slug'] == f"category-{created['id']}"
    for method, url, body in [('POST', '/api/admin/categories', {'name':'x'}),
                              ('PUT', f"/api/admin/categories/{created['id']}", {'name':'x'}),
                              ('DELETE', f"/api/admin/categories/{created['id']}", None)]:
        assert (await client.request(method, url, headers=editor['headers'], json=body)).status_code == 403
    assert (await client.get('/api/admin/categories', headers=editor['headers'])).status_code == 200
    assert (await client.get('/api/admin/categories', headers=identities['viewer']['headers'])).status_code == 403
    for role in ('admin','editor','viewer'):
        names={item['name'] for item in (await client.get('/api/admin/routes',headers=identities[role]['headers'])).json()}
        assert ('categories' in names)==(role=='admin') and ('site-settings' in names)==(role=='admin')
    assert (await client.post('/api/admin/categories', headers=admin['headers'], json={'name':'中文分类'})).status_code == 409
    for value in ({'name':' ', 'slug':None}, {'name':'x','slug':'中文'}, {'name':'x','sort_order':True}, {'name':'x','slug':'category-9999'}):
        assert (await client.post('/api/admin/categories', headers=admin['headers'], json=value)).status_code == 422
    updated = await client.put(f"/api/admin/categories/{created['id']}", headers=admin['headers'], json={'name':'改名', 'slug':''})
    assert updated.json()['slug'] == created['slug']
    other = await category(client, admin, name='其他', slug='other')
    assert (await client.put(f"/api/admin/categories/{other['id']}", headers=admin['headers'], json={'name':'其他','slug':created['slug']})).status_code in (409,422)


async def test_category_rename_filter_published_counts_and_delete_protection(client, identities):
    admin, editor = identities['admin'], identities['editor']
    selected = await category(client, admin, sort_order=-10)
    posts=[]
    for status in ('draft','published'):
        response = await client.post('/api/admin/posts', headers=editor['headers'], json={
            'title':status+'关键词', 'summary':'摘要', 'content':'正文', 'category_id':selected['id'], 'status':status})
        assert response.status_code == 201, response.text
        posts.append(response.json())
    assert (await client.delete(f"/api/admin/categories/{selected['id']}", headers=admin['headers'])).status_code == 409
    response = await client.put(f"/api/admin/categories/{selected['id']}", headers=admin['headers'], json={'name':'新名称', 'sort_order':-10})
    assert response.status_code == 200
    public=(await client.get('/api/categories')).json()
    assert public[0]['id']==selected['id'] and public[0]['name']=='新名称' and public[0]['count']==1 and public[0]['slug']
    assert (await client.get('/api/posts',params={'category':'新名称'})).json()['total']==1
    assert (await client.get(f"/api/posts/{posts[1]['id']}")).json()['category']=='新名称'
    filtered=await client.get('/api/admin/posts',headers=editor['headers'],params={'category_id':selected['id'],'status':'draft','q':'关键词'})
    assert [post['id'] for post in filtered.json()['items']]==[posts[0]['id']]
    assert (await client.get('/api/admin/posts',headers=editor['headers'],params={'q':'%'})).json()['total']==0
    async with SessionLocal() as db:
        rows=(await db.scalars(select(Post).where(Post.category_id==selected['id']))).all()
        assert all(row.category=='新名称' for row in rows)
    for post in posts: assert (await client.delete(f"/api/admin/posts/{post['id']}", headers=editor['headers'])).status_code==204
    assert (await client.delete(f"/api/admin/categories/{selected['id']}", headers=admin['headers'])).status_code==204


async def test_category_rename_and_reference_creation_remain_consistent(client, identities):
    selected=await category(client,identities['admin'])
    rename,created=await asyncio.gather(
        client.put(f"/api/admin/categories/{selected['id']}",headers=identities['admin']['headers'],json={'name':'并发新名'}),
        client.post('/api/admin/posts',headers=identities['editor']['headers'],json={'title':'并发','summary':'摘要','content':'正文','category_id':selected['id']}))
    assert rename.status_code==200 and created.status_code==201
    async with SessionLocal() as db:
        post=await db.get(Post,created.json()['id']);assert post.category=='并发新名'
