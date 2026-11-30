from fastapi import APIRouter, Depends, HTTPException, Query, Response
from typing import Literal
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.posts import post_view
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import current_user, permissions, require
from app.models import Asset, Category, Post, User
from app.schemas import PostInput, PostStatusInput, UserUpdate
from app.services.storage import asset_ids, asset_view, validate_post_assets
from app.services.writing import category_names, category_values, reading_minutes, validate_cover
from app.services.tags import post_tags, replace_tags, tag_filter

router = APIRouter(prefix='/api/admin', tags=['后台管理'])
ADMIN_ROUTES = (
    {'name': 'profile', 'path': '/profile', 'component': 'Profile', 'title': '个人设置', 'permission': 'profile:write'},
    {'name': 'dashboard', 'path': '/dashboard', 'component': 'Dashboard', 'title': '数据概览', 'permission': 'analytics:read'},
    {'name': 'media-library', 'path': '/media', 'component': 'MediaLibrary', 'title': '媒体库', 'permission': 'assets:read'},
    {'name': 'articles', 'path': '/articles', 'component': 'Articles', 'title': '文章管理', 'permission': 'posts:read'},
    {'name': 'article-new', 'path': '/articles/new', 'component': 'Editor', 'title': '写文章', 'permission': 'posts:write', 'hidden': True},
    {'name': 'article-edit', 'path': '/articles/:id/edit', 'component': 'Editor', 'title': '编辑文章', 'permission': 'posts:write', 'hidden': True},
    {'name': 'users', 'path': '/users', 'component': 'Users', 'title': '用户与权限', 'permission': 'users:manage'},
    {'name': 'categories', 'path': '/categories', 'component': 'Categories', 'title': '分类管理', 'permission': 'categories:manage'},
    {'name': 'comments', 'path': '/comments', 'component': 'Comments', 'title': '评论审核', 'permission': 'comments:moderate'},
    {'name': 'site-settings', 'path': '/site-settings', 'component': 'SiteSettings', 'title': '站点设置', 'permission': 'site:manage'},
)


@router.get('/routes')
async def routes(user: User = Depends(current_user)):
    allowed = permissions(user)
    return [route for route in ADMIN_ROUTES if route['permission'] in allowed]


def own_post(post: Post, user: User):
    if user.role != 'admin' and post.author_id != user.id:
        raise HTTPException(403, '只能管理自己创建的文章')


@router.get('/posts')
async def list_posts(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                     status: Literal['draft', 'published'] | None = None,
                     category_id: int | None = Query(None, gt=0), category: str = Query('', max_length=40),
                     q: str = Query('', max_length=100), tag: str = Query('', max_length=64),
                     user: User = Depends(require('posts:read')), db: AsyncSession = Depends(get_db)):
    filters = [] if user.role == 'admin' else [Post.author_id == user.id]
    if status:
        filters.append(Post.status == status)
    if category_id is not None:
        filters.append(Post.category_id == category_id)
    if category.strip():
        filters.append(Post.category_id.in_(select(Category.id).where(Category.name == category.strip())))
    if q.strip():
        pattern = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        filters.append(Post.title.ilike(pattern, escape='\\') | Post.summary.ilike(pattern, escape='\\'))
    if tag.strip():
        filters.append(tag_filter(tag))
    total = await db.scalar(select(func.count()).select_from(Post).where(*filters))
    rows = (await db.scalars(select(Post).where(*filters).order_by(Post.updated_at.desc(), Post.id.desc())
                             .offset((page - 1) * page_size).limit(page_size))).all()
    names = await category_names(rows, db)
    tags = await post_tags(rows, db)
    return {'items': [post_view(post, names=names, tags=tags[post.id]) for post in rows], 'total': total, 'page': page, 'pageSize': page_size}


@router.get('/posts/{post_id}')
async def get_post(post_id: int, user: User = Depends(require('posts:read')), db: AsyncSession = Depends(get_db)):
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(404, '文章不存在')
    own_post(post, user)
    ids = asset_ids(post.content)
    assets = (await db.scalars(select(Asset).where(Asset.id.in_(ids), Asset.state == 'ready'))).all() if ids else []
    cover = await db.get(Asset, post.cover_asset_id) if post.cover_asset_id else None
    tags = await post_tags([post], db)
    return {**post_view(post, True, await category_names([post], db), tags[post.id]), 'attachments': [asset_view(asset) for asset in assets],
            'cover': asset_view(cover) if cover and cover.state == 'ready' else None}


@router.post('/posts', status_code=201)
async def create_post(body: PostInput, user: User = Depends(require('posts:write')), db: AsyncSession = Depends(get_db)):
    if body.is_pinned and user.role != 'admin':
        raise HTTPException(403, '只有管理员可以变更置顶状态')
    classification = await category_values(body, db, creating=True)
    cover = str(body.cover_asset_id) if body.cover_asset_id else None
    await validate_post_assets(body.content, cover, user, db)
    minutes = reading_minutes(body.content)
    post = Post(**body.model_dump(exclude={'category', 'category_id', 'cover_asset_id', 'tags'}), **classification,
                cover_asset_id=cover, author_id=user.id, read_minutes=minutes, reading_time_minutes=minutes)
    db.add(post)
    await db.flush()
    await replace_tags(post, body.tags, db)
    await db.commit()
    await db.refresh(post)
    return post_view(post, True, await category_names([post], db), (await post_tags([post], db))[post.id])


@router.put('/posts/{post_id}')
async def edit_post(post_id: int, body: PostInput, user: User = Depends(require('posts:write')),
                    db: AsyncSession = Depends(get_db)):
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(404, '文章不存在')
    own_post(post, user)
    classification = await category_values(body, db)
    post = await db.scalar(select(Post).where(Post.id == post_id).with_for_update().execution_options(populate_existing=True))
    if not post:
        raise HTTPException(404, '文章不存在')
    own_post(post, user)
    if 'is_pinned' in body.model_fields_set and body.is_pinned != post.is_pinned and user.role != 'admin':
        raise HTTPException(403, '只有管理员可以变更置顶状态')
    cover = (str(body.cover_asset_id) if body.cover_asset_id else None) if 'cover_asset_id' in body.model_fields_set else post.cover_asset_id
    await validate_post_assets(body.content, cover, user, db)
    for key, value in {**body.model_dump(exclude={'category', 'category_id', 'cover_asset_id', 'tags', 'is_pinned'}), **classification, 'cover_asset_id': cover}.items():
        setattr(post, key, value)
    if 'is_pinned' in body.model_fields_set:
        post.is_pinned = body.is_pinned
    if 'tags' in body.model_fields_set:
        await replace_tags(post, body.tags, db)
    post.read_minutes = post.reading_time_minutes = reading_minutes(post.content)
    await db.commit()
    await db.refresh(post)
    return post_view(post, True, await category_names([post], db), (await post_tags([post], db))[post.id])


@router.patch('/posts/{post_id}/status')
async def change_status(post_id: int, body: PostStatusInput, user: User = Depends(require('posts:write')),
                        db: AsyncSession = Depends(get_db)):
    post = await db.scalar(select(Post).where(Post.id == post_id).with_for_update())
    if not post:
        raise HTTPException(404, '文章不存在')
    own_post(post, user)
    if body.status == 'published':
        await validate_post_assets(post.content, post.cover_asset_id, user, db)
    post.status = body.status
    post.read_minutes = post.reading_time_minutes = reading_minutes(post.content)
    await db.commit()
    await db.refresh(post)
    return post_view(post, names=await category_names([post], db), tags=(await post_tags([post], db))[post.id])


@router.delete('/posts/{post_id}', status_code=204)
async def delete_post(post_id: int, user: User = Depends(require('posts:delete')), db: AsyncSession = Depends(get_db)):
    post = await db.scalar(select(Post).where(Post.id == post_id).with_for_update())
    if not post:
        raise HTTPException(404, '文章不存在')
    own_post(post, user)
    await db.delete(post)
    await db.commit()
    return Response(status_code=204)


@router.get('/users')
async def users(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                user: User = Depends(require('users:manage')), db: AsyncSession = Depends(get_db)):
    count = await db.scalar(select(func.count()).select_from(User))
    rows = (await db.scalars(select(User).order_by(User.id).offset((page - 1) * page_size).limit(page_size))).all()
    return {'items': [{'id': row.id, 'email': row.email, 'role': row.role, 'is_active': row.is_active,
                        'createdAt': row.created_at.isoformat()} for row in rows], 'total': count}


@router.patch('/users/{user_id}')
async def edit_user(user_id: int, body: UserUpdate, actor: User = Depends(require('users:manage')),
                    db: AsyncSession = Depends(get_db)):
    target = await db.scalar(select(User).where(User.id == user_id).with_for_update())
    if not target:
        raise HTTPException(404, '用户不存在')
    if target.id == actor.id and (body.role != 'admin' or not body.is_active):
        raise HTTPException(400, '不能撤销自己的管理员权限')
    if target.email.lower() in get_settings().administrators and (body.role != 'admin' or not body.is_active):
        raise HTTPException(400, '不能禁用配置指定的管理员')
    target.role, target.is_active = body.role, body.is_active
    await db.commit()
    return {'id': target.id, 'email': target.email, 'role': target.role, 'is_active': target.is_active}
