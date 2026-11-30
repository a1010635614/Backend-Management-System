import asyncio

import pytest
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models import PostTag, Tag
from app.schemas import PostInput
from app.schemas.tags import normalize_tags

BASE = {'title': '文章', 'summary': '摘要', 'content': '正文', 'status': 'published'}


@pytest.mark.parametrize('values,expected', [([' Vue ', 'ＶＵＥ', 'vue', '中文'], ['vue', '中文']),
    (['Straße', 'STRASSE', 'Ａ  Ｂ', 'a b'], ['a b', 'strasse']), ([], [])])
def test_tag_canonical_identity(values, expected):
    assert normalize_tags(values) == expected
    assert PostInput(**BASE, tags=values).tags == expected


@pytest.mark.parametrize('values', [[' '], ['字' * 25], ['bad\x00'], list('abcdefghi'), None, 'tag', [1], ['a'] * 65])
def test_tag_validation_limits(values):
    with pytest.raises(ValueError):
        PostInput(**BASE, tags=values)


async def create(client, actor, **values):
    response = await client.post('/api/admin/posts', headers=actor['headers'], json={**BASE, **values})
    assert response.status_code == 201, response.text
    return response.json()


async def test_tag_reuse_clear_and_omitted_update_preserves_associations(client, identities):
    actor = identities['editor']
    first = await create(client, actor, tags=['Ｖｕｅ', ' 中文 ', 'vue'])
    second = await create(client, actor, tags=['中文', 'Vue'])
    assert first['tags'] == second['tags'] and len(first['tags']) == 2
    assert all(item['slug'] == f"tag-{item['id']}" for item in first['tags'])
    url = f"/api/admin/posts/{first['id']}"
    kept = await client.put(url, headers=actor['headers'], json={**BASE, 'title': '正文更新'})
    assert kept.status_code == 200 and kept.json()['tags'] == first['tags']
    cleared = await client.put(url, headers=actor['headers'], json={**BASE, 'tags': []})
    assert cleared.json()['tags'] == []
    assert (await client.get(f"/api/posts/{second['id']}")).json()['tags'] == second['tags']


async def test_pin_permission_uses_fresh_state_and_preserves_unchanged_editor_pin(client, identities):
    editor, admin = identities['editor'], identities['admin']
    denied = await client.post('/api/admin/posts', headers=editor['headers'], json={**BASE, 'is_pinned': True, 'tags': ['禁止']})
    assert denied.status_code == 403 and (await client.get('/api/tags')).json() == []
    post = await create(client, editor, tags=['保留'])
    url = f"/api/admin/posts/{post['id']}"
    assert (await client.put(url, headers=admin['headers'], json={**BASE, 'is_pinned': True})).json()['is_pinned'] is True
    for fields in ({}, {'is_pinned': True}):
        response = await client.put(url, headers=editor['headers'], json={**BASE, **fields})
        assert response.status_code == 200 and response.json()['is_pinned'] is True
        assert response.json()['tags'] == post['tags']
    response = await client.put(url, headers=editor['headers'], json={**BASE, 'is_pinned': False, 'tags': ['越权']})
    assert response.status_code == 403
    assert (await client.get(url, headers=editor['headers'])).json()['tags'] == post['tags']
    assert (await client.put(url, headers=identities['other']['headers'], json=BASE)).status_code == 403


async def test_public_tags_filters_counts_and_private_admin_options(client, identities):
    public = await create(client, identities['editor'], tags=['公开', 'tie'])
    other = await create(client, identities['other'], tags=['仅他人草稿'], status='draft')
    own = await create(client, identities['editor'], tags=['自己草稿'], status='draft')
    await create(client, identities['editor'], tags=['公开'])
    tags = (await client.get('/api/tags')).json()
    assert [tag['count'] for tag in tags] == [2, 1]
    assert {tag['name'] for tag in tags} == {'公开', 'tie'}
    slug = next(tag['slug'] for tag in tags if tag['name'] == '公开')
    filtered = (await client.get('/api/posts', params={'tag': slug, 'q': '文章'})).json()
    assert filtered['total'] == 2 and all(any(t['slug'] == slug for t in p['tags']) for p in filtered['items'])
    for slug in ('tag-99999999', other['tags'][0]['slug']):
        response = await client.get('/api/posts', params={'tag': slug})
        assert response.status_code == 200 and response.json()['items'] == [] and response.json()['total'] == 0
    options = (await client.get('/api/admin/tags', headers=identities['editor']['headers'])).json()['items']
    assert '自己草稿' in {t['name'] for t in options} and '仅他人草稿' not in {t['name'] for t in options}
    assert (await client.get('/api/admin/tags', headers=identities['viewer']['headers'])).status_code == 403
    assert (await client.get('/api/admin/posts', headers=identities['editor']['headers'], params={'tag': own['tags'][0]['slug'], 'status': 'draft', 'q': '文章'})).json()['total'] == 1
    assert 'email' not in (await client.get(f"/api/posts/{public['id']}")).json()['author']


async def test_concurrent_creates_share_unique_tags_and_stable_count_order(client, identities):
    results = await asyncio.gather(*(create(client, identities['editor'], title=f'并发{i}', tags=['并发', 'Vue']) for i in range(4)))
    assert all(post['tags'] == results[0]['tags'] for post in results)
    async with SessionLocal() as db:
        assert await db.scalar(select(func.count()).select_from(Tag)) == 2
        assert await db.scalar(select(func.count()).select_from(PostTag)) == 8
    tags = (await client.get('/api/tags')).json()
    assert [t['id'] for t in tags] == sorted(t['id'] for t in tags) and all(t['count'] == 4 for t in tags)
    for result in results:
        assert (await client.delete(f"/api/admin/posts/{result['id']}", headers=identities['editor']['headers'])).status_code == 204
    assert (await client.get('/api/tags')).json() == []
    async with SessionLocal() as db:
        assert await db.scalar(select(func.count()).select_from(PostTag)) == 0
