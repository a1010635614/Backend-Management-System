import re
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Post
from app.schemas import CategoryInput


def category_view(category: Category, count=0):
    return {'id': category.id, 'name': category.name, 'slug': category.slug,
            'sort_order': category.sort_order, 'count': count}


async def category_list(db: AsyncSession, *, public=False):
    join = (Post.category_id == Category.id) & (Post.status == 'published') if public else Post.category_id == Category.id
    rows = (await db.execute(select(Category, func.count(Post.id)).outerjoin(Post, join)
                            .group_by(Category.id).order_by(Category.sort_order, Category.id))).all()
    return [category_view(category, count) for category, count in rows]


async def save_category(body: CategoryInput, db: AsyncSession, identifier: int | None = None):
    category = await db.scalar(select(Category).where(Category.id == identifier).with_for_update()) if identifier else None
    if identifier and not category:
        raise HTTPException(404, '分类不存在')
    if body.slug and re.fullmatch(r'category-\d+', body.slug) and body.slug != f'category-{identifier}':
        raise HTTPException(422, 'category-数字 为自动分类标识保留，请留空或使用其他英文标识')
    try:
        if not category:
            category = Category(name=body.name, slug=body.slug or ('pending-' + uuid4().hex), sort_order=body.sort_order)
            db.add(category)
            await db.flush()
        category.name, category.slug, category.sort_order = body.name, body.slug or f'category-{category.id}', body.sort_order
        await db.flush()
        # Explicit updated_at keeps a category rename from pretending to edit a post.
        await db.execute(update(Post).where(Post.category_id == category.id)
                         .values(category=category.name, updated_at=Post.updated_at))
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, '分类名称或标识已存在') from None
    await db.refresh(category)
    return category_view(category)


async def delete_category(identifier: int, db: AsyncSession):
    category = await db.scalar(select(Category).where(Category.id == identifier).with_for_update())
    if not category:
        raise HTTPException(404, '分类不存在')
    if await db.scalar(select(Post.id).where(Post.category_id == identifier).limit(1)):
        raise HTTPException(409, '分类仍被文章引用，请先调整文章分类')
    try:
        await db.delete(category)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, '分类仍被文章引用，请先调整文章分类') from None
