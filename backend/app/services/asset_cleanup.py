"""Durable tombstones; no database transaction spans remote deletion."""
import asyncio
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import secrets

from fastapi import HTTPException
from qcloud_cos import CosConfig, CosS3Client
from qcloud_cos.cos_exception import CosServiceError
from redis.exceptions import RedisError
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Asset
from app.services.asset_references import count_references

UPLOAD_TTL = 300
CLEANUP_GRACE = 600
RELEASE = "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end"


def delete_after(asset):
    return asset.created_at + timedelta(seconds=CLEANUP_GRACE)


@lru_cache
def cos_delete_client():
    settings = get_settings()
    if not all((settings.cos_bucket, settings.cos_secret_id, settings.cos_secret_key)):
        raise HTTPException(503, 'COS 尚未配置，本地清理记录已保留')
    return CosS3Client(CosConfig(Region=settings.cos_region, SecretId=settings.cos_secret_id,
        SecretKey=settings.cos_secret_key, Scheme='https', Timeout=10, AllowRedirects=False), retry=1)


def delete_remote(key):
    try:
        cos_delete_client().delete_object(Bucket=get_settings().cos_bucket, Key=key)
    except CosServiceError as error:
        try:
            code = error.get_error_code()
        except (KeyError, TypeError):
            code = 'Unknown'
        if code == 'NoSuchKey' or (str(error.get_status_code()) == '404' and code in ('Unknown', '', 'NoSuchObject')):
            return
        raise


async def delete_asset(identifier, user, db, cache, slots):
    if not get_settings().asset_cleanup_enabled:
        raise HTTPException(503, '附件清理尚未启用，当前仅可查看媒体库')
    actor_id, role = user.id, user.role
    asset = await db.get(Asset, identifier)
    if not asset:
        raise HTTPException(404, '附件不存在')
    if role != 'admin' and asset.owner_id != actor_id:
        raise HTTPException(403, '只能删除自己上传的附件')
    lease, owner = 'blog:asset-delete:' + identifier, secrets.token_hex(24)
    try:
        acquired = await cache.set(lease, owner, nx=True, ex=90)
    except RedisError:
        raise HTTPException(503, '清理协调服务暂不可用，请稍后重试') from None
    if not acquired:
        raise HTTPException(409, '附件正在清理，请稍后重试', headers={'Retry-After': '3'})
    cancelled = False
    try:
        asset = await db.scalar(select(Asset).where(Asset.id == identifier).with_for_update()
            .execution_options(populate_existing=True))
        if not asset:
            raise HTTPException(404, '附件不存在')
        if role != 'admin' and asset.owner_id != actor_id:
            raise HTTPException(403, '只能删除自己上传的附件')
        total, _ = await count_references(identifier, db)
        if total:
            raise HTTPException(409, '附件仍被引用，不能删除')
        if asset.state != 'deleting' and datetime.now(timezone.utc) < delete_after(asset):
            raise HTTPException(409, '附件仍在上传保护期内，请稍后重试')
        key = asset.key
        asset.state = 'deleting'
        try:
            await db.commit()  # No connection/transaction is held across COS I/O.
        except Exception:
            await db.rollback()
            raise HTTPException(503, '清理准备未确认，未调用 COS，请稍后重试') from None
        try:
            async with asyncio.timeout(5):
                await slots.acquire()
            async def worker():
                try:
                    await asyncio.to_thread(delete_remote, key)
                finally:
                    slots.release()
            remote_task = asyncio.create_task(worker())
            # A cancelled HTTP waiter must not release the real I/O slot while
            # its non-cancellable SDK thread is still executing.
            remote_task.add_done_callback(lambda task: None if task.cancelled() else task.exception())
            async with asyncio.timeout(30):
                await asyncio.shield(remote_task)
        except asyncio.CancelledError:
            cancelled = True
            raise
        except Exception:
            raise HTTPException(503, 'COS 清理未确认成功，本地记录已保留，请重试清理') from None
        try:
            asset = await db.scalar(select(Asset).where(Asset.id == identifier).with_for_update()
                .execution_options(populate_existing=True))
            if asset is None:
                await db.commit()
                return
            if asset.state != 'deleting' or asset.key != key:
                raise HTTPException(409, '清理状态发生变化，请联系管理员核对')
            total, _ = await count_references(identifier, db)
            if total:
                raise HTTPException(409, '检测到新的引用，本地清理记录已保留')
            await db.delete(asset)
            await db.commit()
        except HTTPException:
            raise
        except Exception:
            await db.rollback()
            raise HTTPException(503, '远端已处理，本地收尾未确认，请刷新后重试') from None
    finally:
        if not cancelled:
            try:
                await cache.eval(RELEASE, 1, lease, owner)
            except RedisError:
                pass  # TTL expires; never release another request's lease.
