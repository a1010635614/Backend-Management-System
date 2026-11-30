from datetime import datetime, timedelta, timezone
import json

import pytest
from sqlalchemy import insert, text

from app.core.database import SessionLocal
from app.models import Event, Post
from app.services import analytics


@pytest.mark.parametrize('raw,expected', [(None,'直接访问'),('','直接访问'),
    ('https://user:secret@EXAMPLE.com:443/private?token=secret#x','example.com'),
    ('https://例子.测试/path','xn--fsqu00a.xn--0zwm56d'),('javascript:alert(1)','未知来源'),
    ('http://127.0.0.1/private','未知来源'),('https://bad host/?secret','未知来源')])
def test_referrers_only_return_safe_normalized_host(raw,expected):
    assert analytics.source_domain(raw)==expected


async def test_trends_whitelist_auth_and_empty_zero_filling(client,identities):
    assert (await client.get('/api/analytics/trends')).status_code==401
    assert (await client.get('/api/analytics/trends',headers=identities['viewer']['headers'])).status_code==403
    for invalid in ('0','8','31','abc','-1'):
        assert (await client.get('/api/analytics/trends',headers=identities['editor']['headers'],params={'days':invalid})).status_code==422
    for days in (7,30):
        response=await client.get('/api/analytics/trends',headers=identities['editor']['headers'],params={'days':days})
        assert response.status_code==200,response.text
        data=response.json()
        assert data['days']==days and data['timezone']=='UTC' and len(data['daily'])==days
        assert data['summary']=={'pv':0,'uv':0} and data['top_posts']==data['referrers']==[]
        assert all(day['pv']==day['uv']==0 for day in data['daily'])


async def test_utc_edges_period_uv_top10_and_source_privacy(client,identities,monkeypatch):
    today=datetime(2026,11,30,tzinfo=timezone.utc)
    monkeypatch.setattr(analytics,'utc_today',lambda:today)
    async with SessionLocal() as db:
        posts=[Post(title=f'公开{i}',summary='摘要',content='正文',category='技术',status='published') for i in range(11)]
        draft=Post(title='隐藏草稿',summary='私密',content='私密',category='技术',status='draft')
        db.add_all([*posts,draft]);await db.flush()
        events=[Event(event_name='pageview',path=f'/posts/{post.id}',visitor_id='same',referrer='https://user:pwd@EXAMPLE.com/path?secret=token',created_at=today) for post in posts]
        events += [Event(event_name='pageview',path=f'/posts/{draft.id}',visitor_id='same',created_at=today),
                   Event(event_name='pageview',path='/',visitor_id='same',created_at=today-timedelta(days=6)),
                   Event(event_name='pageview',path='/',visitor_id='second',referrer='https://EXAMPLE.com/other?email=secret',created_at=today-timedelta(days=29)),
                   Event(event_name='pageview',path='/',visitor_id='outside',created_at=today-timedelta(days=6,seconds=1)),
                   Event(event_name='pageview',path='/',visitor_id='future',created_at=today+timedelta(days=1)),
                   Event(event_name='other',path='/',visitor_id='irrelevant',created_at=today)]
        db.add_all(events);await db.commit()
    value=(await client.get('/api/analytics/trends?days=7',headers=identities['admin']['headers'])).json()
    assert value['summary']=={'pv':13,'uv':1} and value['daily'][0]['pv']==1 and value['daily'][-1]['pv']==12
    assert len(value['top_posts'])==10 and [row['id'] for row in value['top_posts']]==[row.id for row in posts[:10]]
    assert all(row['pv']==1 for row in value['top_posts'])
    assert {'source':'example.com','pv':11} in value['referrers']
    assert not any(secret in json.dumps(value) for secret in ('隐藏草稿','pwd','secret','token','@EXAMPLE'))
    month=(await client.get('/api/analytics/trends?days=30',headers=identities['editor']['headers'])).json()
    assert month['summary']=={'pv':15,'uv':3} and month['daily'][0]['pv']==1
    summary=(await client.get('/api/analytics/summary',headers=identities['admin']['headers'])).json()
    assert set(summary)=={'pv','uv','posts','timezone','daily'}


async def test_analytics_range_query_plan_observation(client,identities):
    today=analytics.utc_today()
    async with SessionLocal() as db:
        await db.execute(insert(Event),[{'event_name':'pageview','path':'/','visitor_id':f'v{i%100}',
            'created_at':today-timedelta(days=i%365)} for i in range(12000)])
        await db.execute(text('ANALYZE analytics_events'))
        statement=text("EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) SELECT count(id),count(DISTINCT visitor_id) FROM analytics_events WHERE created_at>=:start AND created_at<:end AND event_name='pageview'")
        for days in (7,30):
            plan=await db.scalar(statement,{'start':today-timedelta(days=days-1),'end':today+timedelta(days=1)})
            print('ANALYTICS_QUERY_PLAN='+json.dumps({'days':days,'rows':12000,'plan':plan},default=str),flush=True)
            assert plan[0]['Execution Time']>=0
