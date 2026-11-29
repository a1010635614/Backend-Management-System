"""Bounded public projections and deterministic, publication-filtered neighbors."""
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Post


async def public_categories(posts: list[Post], db: AsyncSession) -> dict[int, tuple[str, str]]:
    identifiers = {post.category_id for post in posts if post.category_id is not None}
    if not identifiers:
        return {}
    rows = (await db.execute(select(Category.id, Category.name, Category.slug).where(Category.id.in_(identifiers)))).all()
    return {identifier: (name, slug) for identifier, name, slug in rows}


def category_fields(post: Post, categories: dict) -> dict:
    category = categories.get(post.category_id)
    return {'category': category[0] if category else post.category,
            'category_slug': category[1] if category else None}


async def neighbors(post: Post, db: AsyncSession) -> dict:
    key = tuple_(Post.created_at, Post.id)
    current = (post.created_at, post.id)
    result = {}
    for name, condition, order in (
        ('prev_post', key > current, (Post.created_at.asc(), Post.id.asc())),
        ('next_post', key < current, (Post.created_at.desc(), Post.id.desc())),
    ):
        row = (await db.execute(select(Post.id, Post.title).where(Post.status == 'published', condition)
                                .order_by(*order).limit(1))).first()
        result[name] = {'id': row.id, 'title': row.title} if row else None
    return result


async def archive(db: AsyncSession) -> list[dict]:
    rows = (await db.execute(select(Post.id, Post.title, Post.category, Category.name, Category.slug, Post.created_at)
        .outerjoin(Category, Category.id == Post.category_id).where(Post.status == 'published')
        .order_by(Post.created_at.desc(), Post.id.desc()))).all()
    return [{'id': identifier, 'title': title, 'category': name if name is not None else legacy,
             'category_slug': slug, 'created_at': created.isoformat()}
            for identifier, title, legacy, name, slug, created in rows]
