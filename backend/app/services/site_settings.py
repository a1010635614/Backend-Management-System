from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SiteSettings
from app.schemas import SiteSettingsInput

DEFAULTS = {'site_title': '纸间', 'site_subtitle': '记录生活与思考', 'announcement': None,
            'icp_number': None, 'footer_links': [], 'about_markdown': None}


async def config_view(db: AsyncSession, *, public=False):
    row = await db.get(SiteSettings, 1)
    result = {key: getattr(row, key) if row else value for key, value in DEFAULTS.items()}
    if public:
        for key in ('site_title', 'site_subtitle'):
            result[key] = result[key] or DEFAULTS[key]
    else:
        result['updated_at'] = row.updated_at.isoformat() if row else None
    return result


async def save_config(body: SiteSettingsInput, db: AsyncSession):
    values = body.model_dump()
    statement = insert(SiteSettings).values(id=1, **values)
    await db.execute(statement.on_conflict_do_update(index_elements=[SiteSettings.id],
                    set_={**values, 'updated_at': func.now()}))
    await db.commit()
    # Upserts can leave an earlier GET's identity-map entry stale in the same session.
    db.expire_all()
    return await config_view(db)
