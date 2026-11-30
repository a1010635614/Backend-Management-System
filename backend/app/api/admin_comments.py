from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import require
from app.models import Comment, Post, User
from app.schemas.interactions import CommentStatusInput

router=APIRouter(prefix='/api/admin/comments',tags=['评论审核'])


@router.get('')
async def listing(status:Literal['pending','approved','rejected']|None=None,post_id:int|None=Query(None,gt=0),q:str=Query('',max_length=100),
                  page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),
                  user:User=Depends(require('comments:moderate')),db:AsyncSession=Depends(get_db)):
    conditions=[] if user.role=='admin' else [Post.author_id==user.id]
    if status: conditions.append(Comment.status==status)
    if post_id is not None: conditions.append(Comment.post_id==post_id)
    if q.strip():
        pattern='%'+q.strip().replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
        conditions.append(Comment.content.ilike(pattern,escape='\\') | Comment.author_nickname.ilike(pattern,escape='\\'))
    total=await db.scalar(select(func.count()).select_from(Comment).join(Post).where(*conditions))
    rows=(await db.execute(select(Comment,Post.title).join(Post).where(*conditions).order_by(Comment.created_at.desc(),Comment.id.desc()).offset((page-1)*page_size).limit(page_size))).all()
    return {'items':[{'id':c.id,'post_id':c.post_id,'post_title':title,'root_id':c.root_id,'parent_id':c.parent_id,
                     'author_nickname':c.author_nickname,'author_email':c.author_email,'content':c.content,
                     'status':c.status,'created_at':c.created_at.isoformat()} for c,title in rows],
            'total':total,'page':page,'pageSize':page_size}


async def target(identifier,user,db):
    post_id=await db.scalar(select(Comment.post_id).where(Comment.id==identifier))
    if post_id is None: raise HTTPException(404,'评论不存在')
    post=await db.scalar(select(Post).where(Post.id==post_id).with_for_update())
    if not post: raise HTTPException(404,'评论不存在')
    if user.role!='admin' and post.author_id!=user.id: raise HTTPException(403,'只能审核本人文章下的评论')
    row=await db.scalar(select(Comment).where(Comment.id==identifier).with_for_update())
    if not row: raise HTTPException(404,'评论不存在')
    return row


@router.patch('/{comment_id}')
async def moderate(comment_id:int,body:CommentStatusInput,user:User=Depends(require('comments:moderate')),db:AsyncSession=Depends(get_db)):
    row=await target(comment_id,user,db);row.status=body.status;await db.commit()
    return {'id':row.id,'status':row.status}


@router.delete('/{comment_id}',status_code=204)
async def remove(comment_id:int,user:User=Depends(require('comments:moderate')),db:AsyncSession=Depends(get_db)):
    row=await target(comment_id,user,db);await db.delete(row);await db.commit();return Response(status_code=204)
