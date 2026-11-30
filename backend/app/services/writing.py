"""Shared content rules for full saves and quick publication."""
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Asset, Category, Post, User
from app.schemas import PostInput
from app.services.profiles import IMAGE_TYPES
from app.services.asset_locks import lock_assets


def reading_minutes(content: str) -> int:
    text = re.sub(r'\[\[asset:[a-f0-9-]{36}\]\]', ' ', content)
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', text)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+|<[^>]*>|^\s*`{3,}[^\n]*|^\s*~{3,}[^\n]*', ' ', text, flags=re.MULTILINE)
    units = len(re.findall(r'[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+', text, flags=re.UNICODE))
    return max(1, (units + 499) // 500)


async def category_values(body: PostInput, db: AsyncSession, *, creating=False) -> dict:
    fields = body.model_fields_set
    if not {'category_id', 'category'} & fields:
        return {'category_id': None, 'category': '未分类'} if creating else {}
    if 'category_id' in fields:
        if body.category_id is None:
            if body.category is not None:
                raise HTTPException(422, '分类 ID 与名称不一致')
            return {'category_id': None, 'category': '未分类'}
        query = select(Category).where(Category.id == body.category_id)
    elif body.category:
        query = select(Category).where(Category.name == body.category)
    else:
        return {'category_id': None, 'category': '未分类'}
    # Reference writers lock the category before locking a post. Rename/delete
    # use the same order, preventing stale denormalized names and lock inversion.
    category = await db.scalar(query.with_for_update(read=True))
    if not category:
        raise HTTPException(422, '分类不存在，请重新选择')
    if body.category and body.category != category.name:
        raise HTTPException(422, '分类 ID 与名称不一致')
    return {'category_id': category.id, 'category': category.name}


async def validate_cover(identifier: str | None, user: User, db: AsyncSession) -> None:
    if identifier is None:
        return
    asset = (await lock_assets([identifier], user, db))[identifier]
    if (not asset or asset.state != 'ready' or asset.content_type not in IMAGE_TYPES
            or (user.role != 'admin' and asset.owner_id != user.id)):
        raise HTTPException(400, '封面图片不可用或无权使用')


async def category_names(posts: list[Post], db: AsyncSession) -> dict[int, str]:
    ids = {post.category_id for post in posts if post.category_id is not None}
    return dict((await db.execute(select(Category.id, Category.name).where(Category.id.in_(ids)))).all()) if ids else {}
