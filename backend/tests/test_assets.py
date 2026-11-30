from datetime import datetime, timedelta, timezone
from uuid import uuid4
from sqlalchemy import select
from app.core.database import SessionLocal
from app.models import Asset, Post, SiteSettings, User


async def make_asset(actor, *, state='ready', age=1200, mime='image/png', name='测试图片.png'):
    identifier = str(uuid4())
    async with SessionLocal() as db:
        db.add(Asset(id=identifier, key='uploads/test/'+identifier, filename=name, content_type=mime,
            size=12, owner_id=actor['id'], state=state, created_at=datetime.now(timezone.utc)-timedelta(seconds=age)))
        await db.commit()
    return identifier


async def test_media_list_scoping_filters_and_private_metadata(client, identities):
    editor, other = identities['editor'], identities['other']
    own = await make_asset(editor, name='<img onerror=x>.png')
    foreign = await make_asset(other, name='秘密附件.pdf', mime='application/pdf')
    await make_asset(editor, state='rejected', name='失败.pdf', mime='application/pdf')
    response = await client.get('/api/admin/assets', headers=editor['headers'])
    assert response.status_code == 200 and response.json()['total'] == 2
    assert response.json()['cleanup_enabled'] is False
    assert '秘密附件' not in response.text and 'uploads/test/' not in response.text and '@example.com' not in response.text
    assert all(row['can_delete'] is False for row in response.json()['items'])
    assert (await client.get(f'/api/admin/assets/{foreign}', headers=editor['headers'])).status_code == 403
    assert (await client.get(f'/api/admin/assets/{uuid4()}', headers=editor['headers'])).status_code == 404
    assert (await client.get('/api/admin/assets', headers=identities['viewer']['headers'])).status_code == 403
    selected = (await client.get('/api/admin/assets', headers=editor['headers'], params={'state':'rejected','media_type':'pdf','unreferenced':'true','q':'失败'})).json()
    assert selected['total'] == 1 and selected['items'][0]['preview_path'] is None
    assert (await client.get(f'/api/admin/assets/{own}', headers=editor['headers'])).json()['preview_path'].endswith('/preview')


async def test_exact_all_surface_counts_include_drafts_and_duplicate_markers(client, identities):
    owner = identities['editor']; identifier = await make_asset(owner)
    async with SessionLocal() as db:
        db.add_all([Post(title='私密标题', summary='摘要', content=f'[[asset:{identifier}]]'*2, category='技术',status='draft',author_id=identities['other']['id'],cover_asset_id=identifier),
                    Post(title='公开标题',summary='摘要',content=f'[[asset:{identifier}]]',category='技术',status='published')])
        user=await db.get(User,owner['id']);user.avatar_asset_id=identifier;user.is_active=False
        db.add(SiteSettings(id=1,about_markdown=f'[[asset:{identifier}]]'*3));await db.commit()
    row=(await client.get(f'/api/admin/assets/{identifier}',headers=identities['admin']['headers'])).json()
    assert row['reference_count']==8 and row['references']=={'post_content':3,'post_cover':1,'user_avatar':1,'site_about':3}
    assert row['can_delete'] is False and '私密标题' not in str(row)
    assert (await client.get('/api/admin/assets',headers=identities['admin']['headers'],params={'unreferenced':'true'})).json()['total']==0
    assert (await client.get('/api/admin/assets',headers=identities['admin']['headers'],params={'unreferenced':'false'})).json()['total']==1
