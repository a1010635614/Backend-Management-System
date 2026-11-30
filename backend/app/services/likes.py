from fastapi import HTTPException
from sqlalchemy import update
from app.core.cache import rate_limit
from app.models import Post
from app.services.interaction_guard import reserve, finish


async def like(post, ip, voter, guest, cache, db):
    await rate_limit(cache,'like-traffic:'+ip,30,60)
    key,owner,duplicate=await reserve(cache,'like',post.id,ip,voter,guest=guest)
    if duplicate: return {'likes_count':post.likes_count,'liked':True,'already_liked':True}
    try:
        count=await db.scalar(update(Post).where(Post.id==post.id,Post.status=='published').values(
            likes_count=Post.likes_count+1,updated_at=Post.updated_at).returning(Post.likes_count))
        await db.flush()
    except BaseException:
        await db.rollback();await finish(cache,key,owner,False);raise
    try: await db.commit()
    except Exception:
        raise HTTPException(503,'点赞提交结果暂无法确认，请稍后刷新') from None
    await finish(cache,key,owner,True)
    return {'likes_count':count,'liked':True,'already_liked':False}
