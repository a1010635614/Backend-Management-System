"""Transactional tag reuse and bounded batch projections."""
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Post, PostTag, Tag


def tag_filter(slug):
    return select(PostTag.post_id).join(Tag, Tag.id == PostTag.tag_id).where(
        PostTag.post_id == Post.id, Tag.slug == slug.strip()).exists()


async def post_tags(posts, db: AsyncSession):
    identifiers = [post.id for post in posts]
    result = {identifier: [] for identifier in identifiers}
    if identifiers:
        rows = (await db.execute(select(PostTag.post_id, Tag.id, Tag.name, Tag.slug)
            .join(Tag, Tag.id == PostTag.tag_id).where(PostTag.post_id.in_(identifiers))
            .order_by(Tag.name, Tag.id))).all()
        for post_id, identifier, name, slug in rows:
            result[post_id].append({'id': identifier, 'name': name, 'slug': slug})
    return result


async def replace_tags(post, names, db: AsyncSession):
    identifiers = []
    # All writers acquire potentially shared unique-name locks in this order.
    for name in sorted(names):
        identifier = await db.scalar(text("SELECT nextval(pg_get_serial_sequence('tags','id'))"))
        created = await db.scalar(insert(Tag).values(id=identifier, name=name, slug=f'tag-{identifier}')
            .on_conflict_do_nothing(index_elements=[Tag.name]).returning(Tag.id))
        identifiers.append(created if created is not None else await db.scalar(select(Tag.id).where(Tag.name == name)))
    await db.execute(delete(PostTag).where(PostTag.post_id == post.id))
    if identifiers:
        await db.execute(insert(PostTag), [{'post_id': post.id, 'tag_id': identifier} for identifier in identifiers])
    post.updated_at = func.now()


async def public_tags(db):
    count = func.count(Post.id)
    rows = (await db.execute(select(Tag.id, Tag.name, Tag.slug, count.label('count'))
        .join(PostTag, PostTag.tag_id == Tag.id).join(Post, Post.id == PostTag.post_id)
        .where(Post.status == 'published').group_by(Tag.id)
        .order_by(count.desc(), Tag.id.asc()))).all()
    return [dict(row._mapping) for row in rows]
