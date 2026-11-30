from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import authenticate, bearer
from app.models import Post
from app.schemas.interactions import CommentInput
from app.services import comments, likes
from app.services.interaction_guard import identities

router=APIRouter(prefix='/api/posts',tags=['公开互动'])


async def published(post_id:int,request:Request,db:AsyncSession=Depends(get_db)):
    statement=select(Post).where(Post.id==post_id,Post.status=='published')
    if request.method=='POST': statement=statement.with_for_update()
    post=await db.scalar(statement)
    if not post: raise HTTPException(404,'文章不存在')
    return post


async def optional_user(request,db):
    if 'authorization' not in request.headers: return None
    return await authenticate(request,await bearer(request),db)


@router.get('/{post_id}/comments')
async def list_comments(post:Post=Depends(published),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=50),db:AsyncSession=Depends(get_db)):
    return await comments.tree(post.id,db,page,page_size)


@router.get('/{post_id}/comments/{root_id}/replies')
async def list_replies(root_id:int,post:Post=Depends(published),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=50),db:AsyncSession=Depends(get_db)):
    return await comments.replies(post.id,root_id,db,page,page_size)


@router.post('/{post_id}/comments',status_code=201)
async def comment(body:CommentInput,request:Request,response:Response,post:Post=Depends(published),db:AsyncSession=Depends(get_db)):
    user=await optional_user(request,db)
    ip,voter=identities(request,response,user)
    return await comments.create(post,body,user,ip,voter,request.app.state.redis,db)


@router.post('/{post_id}/like')
async def like(request:Request,response:Response,post:Post=Depends(published),db:AsyncSession=Depends(get_db)):
    user=await optional_user(request,db)
    ip,voter=identities(request,response,user)
    return await likes.like(post,ip,voter,user is None,request.app.state.redis,db)
