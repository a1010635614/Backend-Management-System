import hashlib

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services import feeds

router = APIRouter(prefix='/api', tags=['订阅'])


def xml_response(data, request, media_type):
    etag = '"' + hashlib.sha256(data).hexdigest() + '"'
    headers = {'Content-Type': media_type + '; charset=utf-8', 'Cache-Control': 'public, max-age=300', 'ETag': etag}
    candidates = [value.strip().removeprefix('W/') for value in request.headers.get('if-none-match', '').split(',')]
    return Response(status_code=304, headers=headers) if etag in candidates or '*' in candidates else Response(data, headers=headers)


@router.get('/sitemap.xml')
async def sitemap(request: Request, db: AsyncSession = Depends(get_db)):
    return xml_response(await feeds.sitemap(db), request, 'application/xml')


@router.get('/rss.xml')
async def rss(request: Request, db: AsyncSession = Depends(get_db)):
    return xml_response(await feeds.rss(db), request, 'application/rss+xml')
