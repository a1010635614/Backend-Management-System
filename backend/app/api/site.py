from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.site_settings import config_view

router = APIRouter(prefix='/api/site', tags=['博客'])


@router.get('/config')
async def config(db: AsyncSession = Depends(get_db)):
    return await config_view(db, public=True)
