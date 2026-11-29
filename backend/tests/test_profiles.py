from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.core.database import SessionLocal
from app.models import Asset, User


async def upload(client, actor, content_type='image/png', complete=True):
    client.fixture_state['metadata'] = {'Content-Length': '12', 'Content-Type': content_type}
    response = await client.post('/api/uploads/presign', headers=actor['headers'],
        json={'filename': 'avatar.png', 'contentType': content_type, 'size': 12})
    assert response.status_code == 200, response.text
    identifier = response.json()['id']
    if complete:
        response = await client.post(f'/api/uploads/{identifier}/complete', headers=actor['headers'])
        assert response.status_code == 200, response.text
    return identifier


async def test_profile_patch_is_partial_trimmed_and_self_only(client, identities):
    actor = identities['editor']
    avatar = await upload(client, actor)
    response = await client.patch('/api/auth/me/profile', headers=actor['headers'], json={
        'nickname': '  测试昵称  ', 'bio': '  一段简介\n', 'avatar_asset_id': avatar})
    assert response.status_code == 200, response.text
    assert response.json()['nickname'] == '测试昵称'
    assert response.json()['bio'] == '一段简介'
    assert response.json()['avatar_asset_id'] == avatar
    assert response.json()['email'] == actor['email']
    response = await client.patch('/api/auth/me/profile', headers=actor['headers'], json={'nickname': ' \n', 'bio': '\t '})
    assert response.json()['nickname'] is response.json()['bio'] is None
    assert response.json()['avatar_asset_id'] == avatar  # Omitted does not clear.
    response = await client.get('/api/auth/me', headers=actor['headers'])
    assert response.json()['avatar_asset_id'] == avatar
    response = await client.patch('/api/auth/me/profile', headers=actor['headers'], json={'avatar_asset_id': None})
    assert response.status_code == 200 and response.json()['avatar_asset_id'] is None
    assert (await client.get('/api/media/' + avatar)).status_code == 404
    assert (await client.patch('/api/auth/me/profile', headers=actor['headers'], json={'role': 'admin'})).status_code == 422
    assert (await client.patch('/api/auth/me/profile', headers=identities['viewer']['headers'], json={'bio': 'x'})).status_code == 403
    assert (await client.patch('/api/auth/me/profile', json={'bio': 'x'})).status_code == 401


async def test_avatar_binding_rejects_foreign_invalid_pending_and_non_image(client, identities):
    foreign = await upload(client, identities['other'])
    pending = await upload(client, identities['editor'], complete=False)
    pdf = await upload(client, identities['editor'], content_type='application/pdf')
    for identifier in (foreign, pending, pdf, str(uuid4())):
        result = await client.patch('/api/auth/me/profile', headers=identities['editor']['headers'],
                                     json={'avatar_asset_id': identifier, 'nickname': 'must not save'})
        assert result.status_code == 400
    # Admin may manage posts, but cannot adopt another user's avatar asset.
    assert (await client.patch('/api/auth/me/profile', headers=identities['admin']['headers'],
                              json={'avatar_asset_id': foreign})).status_code == 400
    assert (await client.patch('/api/auth/me/profile', headers=identities['editor']['headers'],
                              json={'avatar_asset_id': 'invalid'})).status_code == 422
    assert (await client.get('/api/auth/me', headers=identities['editor']['headers'])).json()['nickname'] is None


async def test_bound_avatar_is_public_but_draft_and_unbound_files_stay_private(client, identities):
    actor = identities['editor']
    avatar = await upload(client, actor)
    draft_asset = await upload(client, actor)
    draft = await client.post('/api/admin/posts', headers=actor['headers'], json={
        'title': '草稿', 'summary': 'private', 'content': f'[[asset:{draft_asset}]]', 'status': 'draft'})
    assert draft.status_code == 201
    assert (await client.get('/api/media/' + avatar)).status_code == 404
    assert (await client.patch('/api/auth/me/profile', headers=actor['headers'],
                              json={'avatar_asset_id': avatar})).status_code == 200
    result = await client.get('/api/media/' + avatar, follow_redirects=False)
    assert result.status_code == 307 and result.headers['location'].startswith('https://cdn.example.com/uploads/')
    assert 'no-store' in result.headers['cache-control']
    assert result.headers['referrer-policy'] == 'no-referrer'
    assert (await client.get('/api/media/' + draft_asset)).status_code == 404
    async with SessionLocal() as db:
        user = await db.get(User, actor['id']); user.is_active = False; await db.commit()
    assert (await client.get('/api/media/' + avatar)).status_code == 404


async def test_public_authors_are_an_explicit_whitelist_without_email(client, identities):
    actor = identities['editor']
    await client.patch('/api/auth/me/profile', headers=actor['headers'], json={'nickname': ' 作者 ', 'bio': ' 简介 '})
    created = await client.post('/api/admin/posts', headers=actor['headers'], json={
        'title': '公开文章', 'summary': '摘要', 'content': '正文', 'status': 'published'})
    identifier = created.json()['id']
    for url in ('/api/posts', f'/api/posts/{identifier}'):
        result = await client.get(url)
        value = result.json()['items'][0] if url == '/api/posts' else result.json()
        assert value['author'] == {'nickname': '作者', 'bio': '简介', 'avatar_asset_id': None}
        assert actor['email'] not in result.text
        assert set(value['author']) == {'nickname', 'bio', 'avatar_asset_id'}
    await client.patch('/api/auth/me/profile', headers=actor['headers'], json={'nickname': '\n '})
    result = await client.get(f'/api/posts/{identifier}')
    assert result.json()['author']['nickname'] == 'editor'
    assert actor['email'] not in result.text


async def test_avatar_foreign_key_sets_null_on_delete_and_profile_menu_roles(client, identities):
    actor = identities['editor']
    avatar = await upload(client, actor)
    await client.patch('/api/auth/me/profile', headers=actor['headers'], json={'avatar_asset_id': avatar})
    async with SessionLocal() as db:
        await db.execute(delete(Asset).where(Asset.id == avatar)); await db.commit()
        await db.refresh(user := await db.get(User, actor['id']))
        assert user.avatar_asset_id is None
    for role in ('admin', 'editor', 'viewer'):
        result = await client.get('/api/admin/routes', headers=identities[role]['headers'])
        assert any(item['name'] == 'profile' for item in result.json()) == (role != 'viewer')
