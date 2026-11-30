from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import require
from app.models import Asset, User
from app.services.asset_cleanup import delete_after, delete_asset
from app.services.asset_references import reference_counts, SOURCES

router = APIRouter(prefix='/api/admin/assets', tags=['媒体库'])
IMAGES = ('image/jpeg', 'image/png', 'image/webp')


def projection():
    refs = reference_counts()
    counts = [func.coalesce(refs.c[name], 0).label(name) for name in SOURCES]
    total = sum(func.coalesce(refs.c[name], 0) for name in SOURCES)
    nickname = func.coalesce(func.nullif(User.nickname, ''), func.split_part(User.email, '@', 1), '上传者')
    query = select(Asset, nickname.label('nickname'), *counts).outerjoin(User, User.id == Asset.owner_id).outerjoin(refs, refs.c.asset_id == Asset.id)
    return query, total


def view(row):
    asset = row[0]
    counts = {name: int(row._mapping[name]) for name in SOURCES}
    total, enabled = sum(counts.values()), get_settings().asset_cleanup_enabled
    protected = asset.state != 'deleting' and datetime.now(timezone.utc) < delete_after(asset)
    reason = '附件清理尚未启用' if not enabled else '附件仍被引用' if total else '上传保护期内' if protected else None
    return {'id': asset.id, 'filename': asset.filename, 'state': asset.state, 'size': asset.size,
        'content_type': asset.content_type, 'created_at': asset.created_at.isoformat(),
        'uploader': {'id': asset.owner_id, 'nickname': row._mapping['nickname']},
        'reference_count': total, 'references': counts,
        'preview_path': f'/api/uploads/{asset.id}/preview' if asset.state == 'ready' and asset.content_type in IMAGES else None,
        'delete_after': delete_after(asset).isoformat(), 'can_delete': reason is None, 'delete_blocked_reason': reason}


@router.get('')
async def assets(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                 state: Literal['pending', 'ready', 'rejected', 'deleting'] | None = None,
                 media_type: Literal['image', 'pdf', 'other'] | None = None,
                 unreferenced: bool | None = None, q: str = Query('', max_length=100),
                 user: User = Depends(require('assets:read')), db: AsyncSession = Depends(get_db)):
    query, total_refs = projection()
    filters = [] if user.role == 'admin' else [Asset.owner_id == user.id]
    if state: filters.append(Asset.state == state)
    if media_type == 'image': filters.append(Asset.content_type.in_(IMAGES))
    if media_type == 'pdf': filters.append(Asset.content_type == 'application/pdf')
    if media_type == 'other': filters.append(~Asset.content_type.in_((*IMAGES, 'application/pdf')))
    if unreferenced is not None: filters.append(total_refs == 0 if unreferenced else total_refs > 0)
    if q.strip():
        pattern = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        filters.append(Asset.filename.ilike(pattern, escape='\\'))
    query = query.where(*filters)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = (await db.execute(query.order_by(Asset.created_at.desc(), Asset.id.desc()).offset((page-1)*page_size).limit(page_size))).all()
    return {'items': [view(row) for row in rows], 'total': total, 'page': page, 'pageSize': page_size,
            'cleanup_enabled': get_settings().asset_cleanup_enabled}


@router.get('/{asset_id}')
async def detail(asset_id: UUID, user: User = Depends(require('assets:read')), db: AsyncSession = Depends(get_db)):
    query, _ = projection()
    row = (await db.execute(query.where(Asset.id == str(asset_id)))).first()
    if not row: raise HTTPException(404, '附件不存在')
    if user.role != 'admin' and row[0].owner_id != user.id: raise HTTPException(403, '只能查看自己上传的附件')
    return view(row)


@router.delete('/{asset_id}', status_code=204)
async def remove(asset_id: UUID, request: Request, user: User = Depends(require('assets:delete')), db: AsyncSession = Depends(get_db)):
    await delete_asset(str(asset_id), user, db, request.app.state.redis, request.app.state.asset_cleanup_slots)
    return Response(status_code=204)
