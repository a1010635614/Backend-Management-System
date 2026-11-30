from fastapi import HTTPException
from sqlalchemy import select
from app.models import Asset


async def lock_assets(identifiers, user, db, *, own_only=False):
    ids = sorted(set(identifiers))
    if not ids:
        return {}
    rows = (await db.scalars(select(Asset).where(Asset.id.in_(ids)).order_by(Asset.id)
        .with_for_update(read=True).execution_options(populate_existing=True))).all()
    if len(rows) != len(ids) or any(row.state != 'ready' or
        ((own_only or user.role != 'admin') and row.owner_id != user.id) for row in rows):
        raise HTTPException(400, '附件不可用或无权使用，请重新选择')
    return {row.id: row for row in rows}
