import asyncio
from unittest.mock import AsyncMock
from redis.exceptions import RedisError
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import SessionLocal
from app.core.config import get_settings
from app.models import Post
from app.services import interaction_guard
from test_comments import article, send


async def test_parallel_authenticated_likes_are_idempotent_and_preserve_legacy_and_timestamp(client,identities):
    identifier=await article(client,identities)
    async with SessionLocal() as db:
        post=await db.get(Post,identifier);post.likes=7;await db.commit();await db.refresh(post);stamp=post.updated_at
    values=await asyncio.gather(*(client.post(f'/api/posts/{identifier}/like',headers=identities['editor']['headers']) for _ in range(8)))
    assert all(r.status_code==200 for r in values),[r.text for r in values]
    assert sum(not r.json()['already_liked'] for r in values)==1
    assert all(r.json()['likes_count']==1 and r.json()['liked'] for r in values)
    async with SessionLocal() as db:
        post=await db.get(Post,identifier);assert post.likes_count==1 and post.likes==7 and post.updated_at==stamp
    value=(await client.get(f'/api/posts/{identifier}')).json();assert value['likes']==7 and value['likes_count']==1
    assert (await client.get('/api/posts')).json()['items'][0]['likes_count']==1


async def test_guest_cookie_dedupe_cold_ip_limit_and_signature_tampering(client,identities):
    identifier=await article(client,identities)
    first=await client.post(f'/api/posts/{identifier}/like');assert first.status_code==200
    assert 'HttpOnly' in first.headers['set-cookie'] and 'Secure' not in first.headers['set-cookie']
    assert client.cookies.get(interaction_guard.COOKIE)
    second=await client.post(f'/api/posts/{identifier}/like');assert second.status_code==200 and second.json()['already_liked']
    client.cookies.set(interaction_guard.COOKIE,'forged.invalid')
    cold=await client.post(f'/api/posts/{identifier}/like');assert cold.status_code==429 and 'retry-after' in cold.headers
    cache=client.fixture_app.state.redis
    assert max([await cache.ttl(key) for key in await cache.keys('blog:interaction:*')])>86000


async def test_true_burst_is_429_but_ordinary_duplicates_are_200(client,identities):
    identifier=await article(client,identities);headers=identities['editor']['headers']
    for index in range(30): assert (await client.post(f'/api/posts/{identifier}/like',headers=headers)).status_code==200
    result=await client.post(f'/api/posts/{identifier}/like',headers=headers);assert result.status_code==429 and 'retry-after' in result.headers


async def test_redis_failure_is_503_and_no_increment_or_credential_downgrade(client,identities,monkeypatch):
    identifier=await article(client,identities)
    cache=client.fixture_app.state.redis
    monkeypatch.setattr(cache,'eval',AsyncMock(side_effect=RedisError('offline')))
    result=await client.post(f'/api/posts/{identifier}/like');assert result.status_code==503
    result=await send(client,identifier,headers=identities['editor']['headers'],clear=False);assert result.status_code==503
    async with SessionLocal() as db: assert (await db.get(Post,identifier)).likes_count==0


async def test_known_rollback_releases_only_owned_reservation_and_ambiguous_commit_keeps_it(client,identities,monkeypatch):
    identifier=await article(client,identities);cache=client.fixture_app.state.redis
    original=AsyncSession.flush
    async def fail(*args,**kwargs): raise RuntimeError('known flush failure')
    monkeypatch.setattr(AsyncSession,'flush',fail)
    import pytest
    with pytest.raises(Exception): await client.post(f'/api/posts/{identifier}/like',headers=identities['editor']['headers'])
    assert not any([await cache.type(key)=='hash' for key in await cache.keys('blog:interaction:*')])
    monkeypatch.setattr(AsyncSession,'flush',original)
    async def unknown(*args,**kwargs): raise RuntimeError('commit outcome unknown')
    monkeypatch.setattr(AsyncSession,'commit',unknown)
    result=await client.post(f'/api/posts/{identifier}/like',headers=identities['editor']['headers']);assert result.status_code==503
    hashes=[key for key in await cache.keys('blog:interaction:*') if await cache.type(key)=='hash']
    assert len(hashes)==1 and await cache.hget(hashes[0],'state')=='pending'
    assert (await client.post(f'/api/posts/{identifier}/like',headers=identities['editor']['headers'])).status_code==503
    await interaction_guard.finish(cache,hashes,'wrong-owner',False)
    assert await cache.exists(hashes[0])


async def test_production_cookie_secure_and_untrusted_forwarding_header_does_not_change_ip(client,identities,monkeypatch):
    identifier=await article(client,identities)
    monkeypatch.setattr(get_settings(),'app_env','production')
    first=await client.post(f'/api/posts/{identifier}/like',headers={'X-Forwarded-For':'1.2.3.4'})
    assert first.status_code==200 and 'Secure' in first.headers['set-cookie']
    client.cookies.clear()
    second=await client.post(f'/api/posts/{identifier}/like',headers={'X-Forwarded-For':'8.8.8.8'})
    assert second.status_code==429


def test_malformed_visitor_cookie_is_replaced_without_comparison_type_error():
    from starlette.requests import Request
    from starlette.responses import Response
    request=Request({'type':'http','method':'GET','path':'/api/posts/1/comments','headers':[
        (b'cookie',interaction_guard.COOKIE.encode()+b'='+b'a'*48+b'.'+b'\xff'*64)],'client':('127.0.0.1',1234)})
    response=Response()
    ip,voter=interaction_guard.identities(request,response,None)
    assert len(ip)==len(voter)==64 and interaction_guard.COOKIE in response.headers['set-cookie']
