from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require
from app.models import User
from app.schemas import SiteSettingsInput
from app.services.site_settings import config_view, save_config

router = APIRouter(prefix='/api/admin/site', tags=['站点设置'])


@router.get('/config')
async def config(user: User = Depends(require('site:manage')), db: AsyncSession = Depends(get_db)):
    return await config_view(db)


@router.put('/config')
async def update(body: SiteSettingsInput, user: User = Depends(require('site:manage')), db: AsyncSession = Depends(get_db)):
    return await save_config(body, db, user)
