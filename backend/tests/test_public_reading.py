from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from app.core.database import SessionLocal
from app.models import Category, Post


async def fixtures(client, identities):
    async with SessionLocal() as db:
        category = await db.scalar(select(Category).where(Category.slug == 'tech'))
        stamp = datetime(2026, 1, 2, tzinfo=timezone.utc)
        rows = [Post(title=name, summary='摘要', content='private body' if state == 'draft' else '公开正文',
                     category_id=category.id, category='旧分类字符串', status=state,
                     author_id=identities['editor']['id'], created_at=stamp + timedelta(days=offset),
                     read_minutes=2, reading_time_minutes=2)
                for name, state, offset in [('最旧', 'published', -1), ('同秒较旧', 'published', 0),
                    ('秘密草稿', 'draft', 0), ('同秒较新', 'published', 0), ('最新', 'published', 1), ('最新草稿', 'draft', 2)]]
        db.add_all(rows); await db.commit()
        return [{'id': row.id, 'title': row.title, 'status': row.status} for row in rows]


async def test_public_neighbors_have_stable_tie_breaker_and_never_reveal_drafts(client, identities):
    rows = await fixtures(client, identities)
    published = [rows[index] for index in (4, 3, 1, 0)]
    for index, post in enumerate(published):
        response = await client.get(f"/api/posts/{post['id']}")
        assert response.status_code == 200
        value = response.json()
        expected = lambda item: {'id': item['id'], 'title': item['title']}
        assert value['prev_post'] == (expected(published[index - 1]) if index else None)
        assert value['next_post'] == (expected(published[index + 1]) if index + 1 < len(published) else None)
        assert value['category'] == '技术' and value['category_slug'] == 'tech'
        assert value['readMinutes'] == value['reading_time_minutes'] == 2
        assert 'cover_asset_id' in value and set(value['author']) == {'nickname', 'avatar_asset_id', 'bio'}
        assert identities['editor']['email'] not in response.text
        assert '秘密草稿' not in response.text and '最新草稿' not in response.text
    for post in (rows[2], rows[5]):
        assert (await client.get(f"/api/posts/{post['id']}")).status_code == 404


async def test_archive_route_projection_order_and_slug_name_filter_compatibility(client, identities):
    rows = await fixtures(client, identities)
    response = await client.get('/api/posts/archive')
    assert response.status_code == 200  # Must not be consumed by /posts/{post_id}.
    archived = response.json()
    assert [row['id'] for row in archived] == [rows[index]['id'] for index in (4, 3, 1, 0)]
    assert all(set(row) == {'id', 'title', 'category', 'category_slug', 'created_at'} for row in archived)
    assert all(row['category'] == '技术' and row['category_slug'] == 'tech' for row in archived)
    assert 'private body' not in response.text and '草稿' not in response.text
    for params in ({'category': '技术'}, {'category_slug': 'tech'}, {'category': '技术', 'category_slug': 'tech'}):
        value = (await client.get('/api/posts', params=params)).json()
        assert value['total'] == 4 and all(row['category_slug'] == 'tech' for row in value['items'])
    assert (await client.get('/api/posts', params={'category': '生活随笔', 'category_slug': 'tech'})).json()['total'] == 0
    assert (await client.get('/api/posts', params={'category_slug': 'not-found'})).json()['total'] == 0


async def test_empty_archive_and_uncategorized_article_are_safe(client, identities):
    assert (await client.get('/api/posts/archive')).json() == []
    created = await client.post('/api/admin/posts', headers=identities['editor']['headers'],
        json={'title': '无分类', 'summary': '摘要', 'content': '正文', 'status': 'published'})
    value = (await client.get('/api/posts/' + str(created.json()['id']))).json()
    assert value['category_slug'] is None and value['prev_post'] is value['next_post'] is None
