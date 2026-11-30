from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import rate_limit
from app.core.database import get_db
from app.models import Asset, Category, Post
from app.services.categories import category_list
from app.services.public_posts import archive, category_fields, neighbors, public_categories
from app.services.storage import asset_ids, asset_view
from app.services.profiles import DEFAULT_AUTHOR, public_authors
from app.services.tags import post_tags, tag_filter

router = APIRouter(prefix='/api', tags=['博客'])


def post_view(post: Post, detail=False, names=None, tags=None) -> dict:
    value = {'id': post.id, 'title': post.title, 'summary': post.summary, 'category': (names or {}).get(post.category_id, post.category),
             'category_id': post.category_id, 'cover_asset_id': post.cover_asset_id,
             'reading_time_minutes': post.reading_time_minutes,
             'status': post.status, 'readMinutes': post.reading_time_minutes, 'views': post.views,
             'likes': post.likes, 'likes_count': post.likes_count, 'is_pinned': post.is_pinned,
             'tags': tags or [], 'createdAt': post.created_at.isoformat(), 'updatedAt': post.updated_at.isoformat()}
    if detail:
        value['content'] = post.content
    return value


@router.get('/posts')
async def posts(page: int = Query(1, ge=1), page_size: int = Query(9, ge=1, le=50),
                q: str = Query('', max_length=100), category: str = Query('', max_length=60),
                category_slug: str = Query('', max_length=60), tag: str = Query('', max_length=64),
                db: AsyncSession = Depends(get_db)):
    filters = [Post.status == 'published']
    if q.strip():
        pattern = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        filters.append(Post.title.ilike(pattern, escape='\\') | Post.summary.ilike(pattern, escape='\\'))
    if category.strip():
        filters.append(Post.category_id.in_(select(Category.id).where(Category.name == category.strip())))
    if category_slug.strip():
        filters.append(Post.category_id.in_(select(Category.id).where(Category.slug == category_slug.strip().lower())))
    if tag.strip():
        filters.append(tag_filter(tag))
    total = await db.scalar(select(func.count()).select_from(Post).where(*filters))
    rows = (await db.scalars(select(Post).where(*filters).order_by(Post.is_pinned.desc(), Post.created_at.desc(), Post.id.desc())
                             .offset((page - 1) * page_size).limit(page_size))).all()
    authors = await public_authors(rows, db)
    classifications = await public_categories(rows, db)
    tags = await post_tags(rows, db)
    return {'items': [{**post_view(post, tags=tags[post.id]), **category_fields(post, classifications), 'author': authors.get(post.author_id, DEFAULT_AUTHOR)} for post in rows],
            'total': total, 'page': page, 'pageSize': page_size}


@router.get('/categories')
async def categories(db: AsyncSession = Depends(get_db)):
    return await category_list(db, public=True)


@router.get('/posts/archive')
async def post_archive(db: AsyncSession = Depends(get_db)):
    return await archive(db)


@router.get('/posts/{post_id}')
async def detail(post_id: int, db: AsyncSession = Depends(get_db)):
    post = await db.scalar(select(Post).where(Post.id == post_id, Post.status == 'published'))
    if not post:
        raise HTTPException(404, '文章不存在')
    ids = asset_ids(post.content)
    assets = (await db.scalars(select(Asset).where(Asset.id.in_(ids), Asset.state == 'ready'))).all() if ids else []
    authors = await public_authors([post], db)
    classifications = await public_categories([post], db)
    tags = await post_tags([post], db)
    return {**post_view(post, True, tags=tags[post.id]), **category_fields(post, classifications),
            **await neighbors(post, db), 'author': authors.get(post.author_id, DEFAULT_AUTHOR),
            'attachments': [asset_view(asset) for asset in assets]}


@router.post('/posts/{post_id}/view', status_code=202)
async def record_view(post_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    ip = request.client.host if request.client else 'unknown'
    await rate_limit(request.app.state.redis, f'view:{ip}:{post_id}', 1, 60)
    result = await db.execute(update(Post).where(Post.id == post_id, Post.status == 'published').values(views=Post.views + 1))
    if not result.rowcount:
        raise HTTPException(404, '文章不存在')
    await db.commit()
    return {'status': 'accepted'}
