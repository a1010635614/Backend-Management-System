"""Bounded public trees and transactional comment creation."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import aliased
from app.models import Comment
from app.services.interaction_guard import reserve, finish


async def public_view(rows, db):
    ids={row.parent_id for row in rows if row.parent_id}
    parents=(await db.scalars(select(Comment).where(Comment.id.in_(ids),Comment.status=='approved'))).all() if ids else []
    names={p.id:p for p in parents}
    return [{'id':r.id,'root_id':r.root_id,'parent_id':r.parent_id,'author_nickname':r.author_nickname,
             'content':r.content,'created_at':r.created_at.isoformat(),
             'reply_to':{'id':names[r.parent_id].id,'author_nickname':names[r.parent_id].author_nickname}
                        if r.parent_id in names and names[r.parent_id].post_id==r.post_id else None} for r in rows]


def visible(post_id):
    root=aliased(Comment)
    return (Comment.post_id==post_id,Comment.status=='approved',
            (Comment.root_id.is_(None)) | Comment.root_id.in_(select(root.id).where(root.post_id==post_id,root.root_id.is_(None),root.status=='approved')))


async def replies(post_id, root_id, db, page=1, page_size=20):
    root=await db.scalar(select(Comment).where(Comment.id==root_id,Comment.post_id==post_id,Comment.root_id.is_(None),Comment.status=='approved'))
    if not root: raise HTTPException(404,'评论不存在')
    conditions=(*visible(post_id),Comment.root_id==root_id)
    total=await db.scalar(select(func.count()).select_from(Comment).where(*conditions))
    rows=(await db.scalars(select(Comment).where(*conditions).order_by(Comment.created_at,Comment.id).offset((page-1)*page_size).limit(page_size))).all()
    return {'items':await public_view(rows,db),'total':total,'page':page,'pageSize':page_size}


async def tree(post_id, db, page, page_size):
    conditions=(*visible(post_id),Comment.root_id.is_(None))
    total=await db.scalar(select(func.count()).select_from(Comment).where(*conditions))
    comment_total=await db.scalar(select(func.count()).select_from(Comment).where(*visible(post_id)))
    rows=(await db.scalars(select(Comment).where(*conditions).order_by(Comment.created_at.desc(),Comment.id.desc()).offset((page-1)*page_size).limit(page_size))).all()
    values=await public_view(rows,db)
    for value in values:
        children=await replies(post_id,value['id'],db)
        value.update(replies=children['items'],reply_total=children['total'])
    return {'items':values,'total':total,'comment_total':comment_total,'page':page,'pageSize':page_size}


async def create(post, body, user, ip, voter, cache, db):
    parent=root=None
    if body.parent_id:
        parent=await db.scalar(select(Comment).where(Comment.id==body.parent_id,Comment.post_id==post.id,Comment.status=='approved').with_for_update())
        if not parent: raise HTTPException(400,'被回复评论不可用')
        root=parent if parent.root_id is None else await db.scalar(select(Comment).where(Comment.id==parent.root_id,Comment.post_id==post.id,Comment.root_id.is_(None),Comment.status=='approved').with_for_update())
        if not root: raise HTTPException(400,'主评论不可用')
    nickname=(((user.nickname or '').strip() or user.email.partition('@')[0] or '读者')[:40] if user else body.author_nickname)
    if not nickname: raise HTTPException(422,'请填写昵称')
    key,owner,_=await reserve(cache,'comment',post.id,ip,voter,body.content)
    row=Comment(post_id=post.id,root_id=root.id if root else None,parent_id=parent.id if parent else None,
                user_id=user.id if user else None,author_nickname=nickname,author_email=body.author_email,
                content=body.content,ip_hash=ip,status='approved' if user and user.role in ('admin','editor') else 'pending')
    # Flush failures are known rollbacks. An ambiguous COMMIT must retain the reservation.
    try: db.add(row);await db.flush()
    except BaseException:
        await db.rollback();await finish(cache,key,owner,False);raise
    try: await db.commit()
    except Exception:
        raise HTTPException(503,'评论提交结果暂无法确认，请稍后查看，勿重复提交') from None
    await finish(cache,key,owner,True)
    return {'id':row.id,'status':row.status,'root_id':row.root_id}
