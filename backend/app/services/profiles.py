"""Explicit private/public profile serialization and owner-only avatar binding."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import permissions, session_error
from app.models import Asset, Post, User
from app.schemas import ProfileUpdate
from app.services.asset_locks import lock_assets

IMAGE_TYPES = frozenset(('image/jpeg', 'image/png', 'image/webp'))
DEFAULT_AUTHOR = {'nickname': '纸间作者', 'avatar_asset_id': None, 'bio': None}


def user_view(user: User) -> dict:
    return {'id': user.id, 'email': user.email, 'role': user.role, 'permissions': permissions(user),
            'nickname': user.nickname, 'avatar_asset_id': user.avatar_asset_id, 'bio': user.bio}


async def public_authors(posts: list[Post], db: AsyncSession) -> dict[int, dict]:
    ids = {post.author_id for post in posts if post.author_id is not None}
    if not ids:
        return {}
    rows = (await db.scalars(select(User).where(User.id.in_(ids)))).all()
    # Never serialize User itself into a public response (including its email/id/role).
    return {user.id: {'nickname': user.nickname or user.email.partition('@')[0],
                      'avatar_asset_id': user.avatar_asset_id if user.is_active else None,
                      'bio': user.bio} for user in rows}


async def update_profile(body: ProfileUpdate, user: User, db: AsyncSession) -> dict:
    current = await db.scalar(select(User).where(User.id == user.id).with_for_update()
                              .execution_options(populate_existing=True))
    if not current or not current.is_active:
        raise session_error('账号不可用')
    if 'profile:write' not in permissions(current):
        raise HTTPException(403, '没有执行此操作的权限')
    values = body.model_dump(exclude_unset=True)
    if values.get('avatar_asset_id') is not None:
        identifier = str(values['avatar_asset_id'])
        avatar = (await lock_assets([identifier], current, db, own_only=True))[identifier]
        if (not avatar or avatar.owner_id != current.id or avatar.state != 'ready'
                or avatar.content_type not in IMAGE_TYPES):
            raise HTTPException(400, '头像附件不可用')
        values['avatar_asset_id'] = identifier
    for key, value in values.items():
        setattr(current, key, value)
    await db.commit()
    await db.refresh(current)
    return user_view(current)
