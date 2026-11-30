import asyncio
from datetime import datetime, timedelta, timezone
import threading
from uuid import uuid4

import pytest
from qcloud_cos.cos_exception import CosServiceError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Asset, Post, SiteSettings, User
from app.services import asset_cleanup, storage
from app.services.asset_locks import lock_assets
from test_assets import make_asset


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setattr(get_settings(),'asset_cleanup_enabled',True)


async def test_disabled_cleanup_returns_503_before_mutation_or_cos(client,identities):
    actor=identities['editor'];identifier=await make_asset(actor)
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==503
    assert not client.fixture_state['delete_calls']
    async with SessionLocal() as db:assert (await db.get(Asset,identifier)).state=='ready'


@pytest.mark.parametrize('surface',['draft','published','cover','avatar','about'])
async def test_referenced_asset_delete_is_always_409(client,identities,enabled,surface):
    actor=identities['editor'];identifier=await make_asset(actor)
    async with SessionLocal() as db:
        if surface in ('draft','published','cover'):
            db.add(Post(title='引用',summary='摘要',content=f'[[asset:{identifier}]]' if surface!='cover' else '正文',status=surface if surface!='cover' else 'draft',category='技术',cover_asset_id=identifier if surface=='cover' else None))
        elif surface=='avatar':(await db.get(User,actor['id'])).avatar_asset_id=identifier
        else:db.add(SiteSettings(id=1,about_markdown=f'[[asset:{identifier}]]'))
        await db.commit()
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==409
    assert not client.fixture_state['delete_calls']


@pytest.mark.parametrize('state',['pending','ready','rejected'])
async def test_recent_signed_upload_protected_for_all_states(client,identities,enabled,state):
    actor=identities['editor'];identifier=await make_asset(actor,state=state,age=30)
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==409
    assert not client.fixture_state['delete_calls']


async def test_delete_owner_privacy_and_success(client,identities,enabled):
    actor=identities['editor'];identifier=await make_asset(identities['other'])
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==403
    assert (await client.delete(f'/api/admin/assets/{uuid4()}',headers=actor['headers'])).status_code==404
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=identities['admin']['headers'])).status_code==204
    async with SessionLocal() as db:assert await db.get(Asset,identifier) is None
    assert len(client.fixture_state['delete_calls'])==1


@pytest.mark.parametrize('error,success',[(CosServiceError('DELETE',{'code':'NoSuchKey'},404),True),
    (CosServiceError('DELETE',{'code':'NoSuchBucket'},404),False),
    (CosServiceError('DELETE',{'code':'AccessDenied'},403),False),(OSError('network private endpoint'),False)])
async def test_cos_errors_never_silently_remove_database_record(client,identities,enabled,error,success):
    actor=identities['editor'];identifier=await make_asset(actor);client.fixture_state['delete_error']=error
    response=await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])
    assert response.status_code==(204 if success else 503)
    assert 'private endpoint' not in response.text
    async with SessionLocal() as db:
        row=await db.get(Asset,identifier);assert row is None if success else row.state=='deleting'
    if not success:
        client.fixture_state['delete_error']=None
        assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==204


@pytest.mark.parametrize('surface',['body','cover','avatar','about'])
async def test_tombstone_wins_and_all_binding_endpoints_reject(client,identities,enabled,monkeypatch,surface):
    actor=identities['editor'];identifier=await make_asset(actor)
    started,release=threading.Event(),threading.Event()
    def remote(key):started.set();assert release.wait(8)
    monkeypatch.setattr(asset_cleanup,'delete_remote',remote)
    task=asyncio.create_task(client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers']))
    try:
        assert await asyncio.to_thread(started.wait,3)
        # A separate transaction can acquire the row lock while COS is blocked.
        async with SessionLocal() as db:
            await db.execute(__import__('sqlalchemy').text("SET LOCAL lock_timeout='500ms'"))
            row=await db.scalar(select(Asset).where(Asset.id==identifier).with_for_update())
            assert row.state=='deleting'
        if surface in ('body','cover'):
            value={'title':'引用','summary':'摘要','content':f'[[asset:{identifier}]]' if surface=='body' else '正文','cover_asset_id':identifier if surface=='cover' else None}
            result=await client.post('/api/admin/posts',headers=actor['headers'],json=value)
        elif surface=='avatar':result=await client.patch('/api/auth/me/profile',headers=actor['headers'],json={'avatar_asset_id':identifier})
        else:result=await client.put('/api/admin/site/config',headers=identities['admin']['headers'],json={'about_markdown':f'[[asset:{identifier}]]'})
        assert result.status_code==400,result.text
        assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==409
    finally:release.set()
    assert (await task).status_code==204


async def test_reference_commit_wins_before_delete_recheck(client,identities,enabled):
    actor=identities['editor'];identifier=await make_asset(actor)
    async with SessionLocal() as db:
        user=await db.get(User,actor['id']);await lock_assets([identifier],user,db)
        task=asyncio.create_task(client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers']))
        await asyncio.sleep(.08)
        assert not task.done() and not client.fixture_state['delete_calls']
        db.add(Post(title='并发草稿',summary='摘要',content=f'[[asset:{identifier}]]',category='技术',status='draft',author_id=actor['id']))
        await db.commit()
    assert (await task).status_code==409 and not client.fixture_state['delete_calls']


async def test_late_complete_head_cannot_revive_deleted_asset(client,identities,enabled,monkeypatch):
    actor=identities['editor'];identifier=await make_asset(actor,state='pending')
    started,release=threading.Event(),threading.Event()
    class Cos:
        def head_object(self,**kwargs):started.set();assert release.wait(8);return {'Content-Length':'12','Content-Type':'image/png'}
    monkeypatch.setattr(storage,'cos_client',lambda:Cos())
    task=asyncio.create_task(client.post(f'/api/uploads/{identifier}/complete',headers=actor['headers']))
    try:
        assert await asyncio.to_thread(started.wait,3)
        assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==204
    finally:release.set()
    assert (await task).status_code in (404,409)
    async with SessionLocal() as db:assert await db.get(Asset,identifier) is None


async def test_final_database_failure_keeps_retryable_tombstone(client,identities,enabled,monkeypatch):
    actor=identities['editor'];identifier=await make_asset(actor)
    original=AsyncSession.commit
    async def failing(db):
        if any(isinstance(row,Asset) for row in db.deleted):raise SQLAlchemyError('private database fault')
        return await original(db)
    monkeypatch.setattr(AsyncSession,'commit',failing)
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==503
    async with SessionLocal() as db:assert (await db.get(Asset,identifier)).state=='deleting'
    monkeypatch.setattr(AsyncSession,'commit',original)
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==204


async def test_cancelled_delete_retains_tombstone_then_lease_expiry_allows_retry(client,identities,enabled,monkeypatch):
    actor=identities['editor'];identifier=await make_asset(actor)
    started,release=threading.Event(),threading.Event()
    def remote(key):started.set();release.wait(3)
    monkeypatch.setattr(asset_cleanup,'delete_remote',remote)
    task=asyncio.create_task(client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers']))
    for _ in range(100):
        if started.is_set():break
        await asyncio.sleep(.01)
    assert started.is_set();task.cancel()
    with pytest.raises(asyncio.CancelledError):await task
    release.set()
    async with SessionLocal() as db:assert (await db.get(Asset,identifier)).state=='deleting'
    await client.fixture_app.state.redis.delete('blog:asset-delete:'+identifier)
    monkeypatch.setattr(asset_cleanup,'delete_remote',lambda key:None)
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==204


async def test_unconfirmed_prepare_commit_never_calls_cos(client,identities,enabled,monkeypatch):
    actor=identities['editor'];identifier=await make_asset(actor)
    original=AsyncSession.commit
    async def failing(db):
        if any(isinstance(row,Asset) and row.state=='deleting' for row in db.dirty):raise SQLAlchemyError('fixture prepare failure')
        return await original(db)
    monkeypatch.setattr(AsyncSession,'commit',failing)
    assert (await client.delete(f'/api/admin/assets/{identifier}',headers=actor['headers'])).status_code==503
    assert not client.fixture_state.get('delete_calls')
    async with SessionLocal() as db:assert (await db.get(Asset,identifier)).state=='ready'


async def test_opposite_body_cover_bindings_use_one_sorted_lock_set(client,identities):
    actor=identities['editor'];first=await make_asset(actor);second=await make_asset(actor)
    async def save(body,cover):return await client.post('/api/admin/posts',headers=actor['headers'],json={'title':'并发锁顺序','summary':'摘要','content':f'[[asset:{body}]]','cover_asset_id':cover})
    results=await asyncio.gather(save(first,second),save(second,first))
    assert all(result.status_code==201 for result in results),[r.text for r in results]
