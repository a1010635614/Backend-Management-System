from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require
from app.models import Post, PostTag, Tag, User
from app.services.tags import public_tags

router = APIRouter(prefix='/api', tags=['标签'])


@router.get('/tags')
async def tags(db: AsyncSession = Depends(get_db)):
    return await public_tags(db)


@router.get('/admin/tags')
async def admin_tags(q: str = Query('', max_length=100), page: int = Query(1, ge=1),
                     page_size: int = Query(50, ge=1, le=100),
                     user: User = Depends(require('posts:read')), db: AsyncSession = Depends(get_db)):
    filters = []
    if user.role != 'admin':
        filters.append(select(PostTag.tag_id).join(Post, Post.id == PostTag.post_id)
            .where(PostTag.tag_id == Tag.id, (Post.status == 'published') | (Post.author_id == user.id)).exists())
    if q.strip():
        pattern = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        filters.append(Tag.name.ilike(pattern, escape='\\'))
    total = await db.scalar(select(func.count()).select_from(Tag).where(*filters))
    rows = (await db.scalars(select(Tag).where(*filters).order_by(Tag.name, Tag.id)
        .offset((page - 1) * page_size).limit(page_size))).all()
    return {'items': [{'id': row.id, 'name': row.name, 'slug': row.slug} for row in rows],
            'total': total, 'page': page, 'pageSize': page_size}
