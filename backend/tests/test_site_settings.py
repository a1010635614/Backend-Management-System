import pytest
from sqlalchemy import delete, text
from sqlalchemy.exc import IntegrityError
from app.core.database import SessionLocal
from app.models import SiteSettings


async def test_site_defaults_normalized_singleton_and_permissions(client, identities):
    public=(await client.get('/api/site/config')).json()
    assert public['site_title']=='纸间' and public['footer_links']==[] and 'id' not in public and 'updated_at' not in public
    for role in ('editor','viewer'):
        assert (await client.get('/api/admin/site/config',headers=identities[role]['headers'])).status_code==403
        assert (await client.put('/api/admin/site/config',headers=identities[role]['headers'],json={})).status_code==403
    response=await client.put('/api/admin/site/config',headers=identities['admin']['headers'],json={
        'site_title':'  标题 ', 'site_subtitle':' \n ', 'announcement':' 公告 ', 'icp_number':' 备案 ',
        'footer_links':[{'name':' 参考 ', 'url':' https://example.com/docs '}], 'about_markdown':' # 关于\n'})
    assert response.status_code==200,response.text
    value=response.json();assert value['site_title']=='标题' and value['site_subtitle'] is None and value['about_markdown']=='# 关于'
    assert value['footer_links']==[{'name':'参考','url':'https://example.com/docs'}]
    assert (await client.get('/api/site/config')).json()['site_subtitle']=='记录生活与思考'
    async with SessionLocal() as db:
        with pytest.raises(IntegrityError):
            db.add(SiteSettings(id=2));await db.commit()
        await db.rollback()
        await db.execute(delete(SiteSettings));await db.commit()
    assert (await client.get('/api/site/config')).json()['site_title']=='纸间'
    assert (await client.put('/api/admin/site/config',headers=identities['admin']['headers'],json={})).status_code==200


@pytest.mark.parametrize('url',['javascript:alert(1)','data:text/html,test','//example.com','ftp://example.com','https://user:pass@example.com','https://example.com\\evil','https://example.com/\npath','http://','https://example.com:bad'])
async def test_footer_links_reject_dangerous_or_malformed_urls(client,identities,url):
    response=await client.put('/api/admin/site/config',headers=identities['admin']['headers'],json={'footer_links':[{'name':'x','url':url}]})
    assert response.status_code==422


@pytest.mark.parametrize('links',[[{'name':'x','url':'https://example.com'}]*21,[{'name':'x'*61,'url':'https://example.com'}],[{'name':'x','url':'https://example.com/'+'x'*2048}],[{'name':' ','url':'https://example.com'}]])
async def test_footer_link_count_and_lengths_are_bounded(client,identities,links):
    assert (await client.put('/api/admin/site/config',headers=identities['admin']['headers'],json={'footer_links':links})).status_code==422


async def test_about_asset_validation_is_admin_compatible_without_public_media_grant(client,identities):
    from test_assets import make_asset
    identifier=await make_asset(identities['editor'])
    endpoint='/api/admin/site/config';headers=identities['admin']['headers']
    for about in (None,'纯文本',f'[[asset:{identifier}]]'):
        response=await client.put(endpoint,headers=headers,json={'about_markdown':about,'site_title':'兼容更新'})
        assert response.status_code==200,response.text
    assert (await client.get('/api/media/'+identifier)).status_code==404
    async with SessionLocal() as db:
        from app.models import Asset
        (await db.get(Asset,identifier)).state='deleting';await db.commit()
    assert (await client.put(endpoint,headers=headers,json={'about_markdown':f'[[asset:{identifier}]]'})).status_code==400
