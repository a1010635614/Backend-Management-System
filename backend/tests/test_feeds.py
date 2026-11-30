from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.database import SessionLocal
from app.models import Post
from app.services.feeds import description


@pytest.mark.parametrize('value', ['javascript:bad', 'https://good.example/path', 'https://user:pass@good.example',
    'https://good.example?x', 'https://good.example#', 'https://bad host', 'https://bad\\host', 'https://good.example:0', ''])
def test_controlled_origin_rejects_unsafe_values(value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, site_base_url=value)


def test_production_requires_https_and_xml_summary_fallback():
    with pytest.raises(ValidationError, match='HTTPS SITE_BASE_URL'):
        Settings(_env_file=None, app_env='production', site_base_url='http://localhost')
    assert Settings(_env_file=None, site_base_url='https://safe.example/').site_base_url == 'https://safe.example'
    text = description('  ', '# 标题\n**正文** [[asset:f7b273ca-25f4-47bf-b1b7-010781746c61]] <script>bad()</script> [链接](https://example.com)')
    assert '标题' in text and '正文' in text and 'asset:' not in text and 'bad()' not in text and '<' not in text
    assert description('优先摘要', '正文') == '优先摘要'
    assert description('', '[[asset:uuid]]') == '阅读全文'


async def test_xml_routes_canonical_links_escaping_and_draft_isolation(client, identities):
    router = Path(__file__).resolve().parents[2] / 'frontend-web/src/router/index.ts'
    assert "path:'/posts/:id'" in router.read_text(encoding='utf-8')
    async with SessionLocal() as db:
        first = Post(title='中文 < & ]]> \x01', summary='', content='# 正文摘要\n[[asset:uuid]]',
                     category='技术', status='published', author_id=identities['editor']['id'])
        draft = Post(title='秘密草稿', summary='私密摘要', content='私密正文', category='技术', status='draft')
        db.add_all([first, draft]); await db.commit()
        first_id, draft_id = first.id, draft.id
    urls = set()
    for endpoint, mime in (('sitemap.xml', 'application/xml'), ('rss.xml', 'application/rss+xml')):
        response = await client.get('/api/' + endpoint, headers={'X-Forwarded-Host': 'poison.example'})
        assert response.status_code == 200 and response.headers['content-type'] == mime + '; charset=utf-8'
        assert response.headers['cache-control'] == 'public, max-age=300'
        root = ET.fromstring(response.content)
        assert '秘密草稿' not in response.text and f'/posts/{draft_id}<' not in response.text
        assert 'poison.example' not in response.text and 'private@example' not in response.text
        if endpoint == 'sitemap.xml':
            urls = {node.text for node in root.findall('{*}url/{*}loc')}
            assert urls == {'https://blog.example.com' + path for path in ('/', '/archive', '/about', f'/posts/{first_id}')}
            assert not any('/admin' in url or '/login' in url for url in urls)
        else:
            assert root.findtext('channel/item/title') == '中文 < & ]]> '
            assert root.findtext('channel/item/link') == f'https://blog.example.com/posts/{first_id}'
            assert root.findtext('channel/item/description') == '正文摘要' and 'asset:' not in response.text
        assert (await client.get('/api/' + endpoint, headers={'If-None-Match': response.headers['etag']})).status_code == 304
    assert (await client.get('/api/rss.xml', headers={'Host': 'poison.example'})).status_code == 400
    async with SessionLocal() as db:
        post = await db.get(Post, first_id); post.status = 'draft'; await db.commit()
    assert not ET.fromstring((await client.get('/api/rss.xml')).content).findall('channel/item')
