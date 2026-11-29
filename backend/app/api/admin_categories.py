from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require
from app.models import User
from app.schemas import CategoryInput
from app.services.categories import category_list, delete_category, save_category

router = APIRouter(prefix='/api/admin/categories', tags=['分类管理'])


@router.get('')
async def categories(user: User = Depends(require('categories:read')), db: AsyncSession = Depends(get_db)):
    return await category_list(db, public=user.role != 'admin')


@router.post('', status_code=201)
async def create(body: CategoryInput, user: User = Depends(require('categories:manage')), db: AsyncSession = Depends(get_db)):
    return await save_category(body, db)


@router.put('/{identifier}')
async def edit(identifier: int, body: CategoryInput, user: User = Depends(require('categories:manage')), db: AsyncSession = Depends(get_db)):
    return await save_category(body, db, identifier)


@router.delete('/{identifier}', status_code=204)
async def remove(identifier: int, user: User = Depends(require('categories:manage')), db: AsyncSession = Depends(get_db)):
    await delete_category(identifier, db)
    return Response(status_code=204)
