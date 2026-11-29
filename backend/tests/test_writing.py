import importlib.util
from pathlib import Path
import warnings
import pytest
from sqlalchemy import delete
from app.core.database import Base,SessionLocal
from app.models import Asset,Post
from app.services.writing import reading_minutes
from app.schemas import CategoryInput,SiteSettingsInput
from pydantic import ValidationError


def test_reading_algorithm_is_frozen_in_migration_and_ignores_markup():
    path=Path(__file__).resolve().parents[1]/'alembic/versions/0005_admin_core.py'
    spec=importlib.util.spec_from_file_location('migration_0005',path);migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    samples=['','# 标题\n正文','中文'*501,'word '*501,'[[asset:f7b273ca-25f4-47bf-b1b7-010781746c61]]','[文字](https://example.com/'+'x'*1000+')','```python\nprint(1)\n```']
    for value in samples: assert reading_minutes(value)==migration.reading_minutes(value)
    assert reading_minutes('中'*501)==2 and reading_minutes('hello '*500)==1
    assert reading_minutes('[文字](https://example.com/'+'x'*1000+')')==1
    with warnings.catch_warnings():
        warnings.simplefilter('error');list(Base.metadata.sorted_tables)
    fk=next(iter(Post.__table__.c.cover_asset_id.foreign_keys))
    assert fk.use_alter and fk.name=='fk_posts_cover_asset_id' and fk.ondelete=='SET NULL'


def test_category_and_settings_validation_without_network():
    assert CategoryInput(name=' 中文 ',slug=' ').model_dump()=={'name':'中文','slug':None,'sort_order':0}
    assert CategoryInput(name='x',slug=' MY-SLUG ').slug=='my-slug'
    value=SiteSettingsInput(site_title=' \t',footer_links=[{'name':' 示例 ','url':' https://example.com/path '}])
    assert value.site_title is None and value.footer_links[0].name=='示例'
    for url in ('javascript:alert(1)','//example.com','https://..','https://bad_host.example','https://user@example.com','https://example.com/\npath'):
        with pytest.raises(ValidationError):SiteSettingsInput(footer_links=[{'name':'x','url':url}])


async def upload(client,actor,mime='image/png',complete=True):
    client.fixture_state['metadata']={'Content-Length':'12','Content-Type':mime}
    response=await client.post('/api/uploads/presign',headers=actor['headers'],json={'filename':'cover.png','contentType':mime,'size':12})
    assert response.status_code==200,response.text
    identifier=response.json()['id']
    if complete: assert (await client.post(f'/api/uploads/{identifier}/complete',headers=actor['headers'])).status_code==200
    return identifier


async def test_cover_publication_privacy_clear_fk_and_status_ownership(client,identities):
    actor=identities['editor'];cover=await upload(client,actor)
    created=await client.post('/api/admin/posts',headers=actor['headers'],json={'title':'封面','summary':'摘要','content':'中'*501,'cover_asset_id':cover})
    assert created.status_code==201,created.text
    post=created.json();assert post['reading_time_minutes']==post['readMinutes']==2
    assert (await client.get('/api/media/'+cover)).status_code==404
    assert (await client.get(f'/api/uploads/{cover}/preview',headers=actor['headers'])).status_code==200
    assert (await client.patch(f"/api/admin/posts/{post['id']}/status",headers=identities['other']['headers'],json={'status':'published'})).status_code==403
    assert (await client.patch(f"/api/admin/posts/{post['id']}/status",headers=identities['viewer']['headers'],json={'status':'published'})).status_code==403
    assert (await client.patch(f"/api/admin/posts/{post['id']}/status",headers=actor['headers'],json={'status':'published'})).status_code==200
    assert (await client.get('/api/media/'+cover,follow_redirects=False)).status_code==307
    await client.patch(f"/api/admin/posts/{post['id']}/status",headers=actor['headers'],json={'status':'draft'})
    assert (await client.get('/api/media/'+cover)).status_code==404
    update={'title':'封面','summary':'摘要','content':'正文','cover_asset_id':None}
    assert (await client.put(f"/api/admin/posts/{post['id']}",headers=actor['headers'],json=update)).json()['cover_asset_id'] is None
    update['cover_asset_id']=cover
    await client.put(f"/api/admin/posts/{post['id']}",headers=actor['headers'],json=update)
    async with SessionLocal() as db:
        await db.execute(delete(Asset).where(Asset.id==cover));await db.commit()
        assert (await db.get(Post,post['id'])).cover_asset_id is None


async def test_cover_validation_and_publish_rechecks_all_assets(client,identities):
    actor=identities['editor'];foreign=await upload(client,identities['other']);pending=await upload(client,actor,complete=False);pdf=await upload(client,actor,mime='application/pdf')
    for identifier in (foreign,pending,pdf,'f7b273ca-25f4-47bf-b1b7-010781746c61'):
        assert (await client.post('/api/admin/posts',headers=actor['headers'],json={'title':'x','summary':'y','content':'z','cover_asset_id':identifier})).status_code==400
    assert (await client.post('/api/admin/posts',headers=actor['headers'],json={'title':'x','summary':'y','content':'z','category_id':99999})).status_code==422
    cover=await upload(client,actor);body_asset=await upload(client,actor)
    response=await client.post('/api/admin/posts',headers=actor['headers'],json={'title':'x','summary':'y','content':f'[[asset:{body_asset}]]','cover_asset_id':cover})
    identifier=response.json()['id']
    async with SessionLocal() as db:
        asset=await db.get(Asset,cover);asset.state='rejected';await db.commit()
    assert (await client.patch(f'/api/admin/posts/{identifier}/status',headers=actor['headers'],json={'status':'published'})).status_code==400
    async with SessionLocal() as db:
        asset=await db.get(Asset,cover);asset.state='ready';other=await db.get(Asset,body_asset);other.state='rejected';await db.commit()
    assert (await client.patch(f'/api/admin/posts/{identifier}/status',headers=actor['headers'],json={'status':'published'})).status_code==400
    assert (await client.get(f'/api/posts/{identifier}')).status_code==404
