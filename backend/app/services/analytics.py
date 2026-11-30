"""UTC calendar windows and privacy-preserving aggregates."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import ipaddress
import re
from urllib.parse import urlsplit

from sqlalchemy import Date, String, cast, func, select
from app.models import Event, Post


def utc_today():
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def source_domain(value):
    if not value:
        return '直接访问'
    try:
        if any(ord(c) <= 32 or ord(c) == 127 for c in value) or '\\' in value:
            return '未知来源'
        url = urlsplit(value)
        if url.scheme not in ('http', 'https') or not url.hostname:
            return '未知来源'
        name = url.hostname.rstrip('.').encode('idna').decode('ascii').lower()
        try:
            ipaddress.ip_address(name)
            return '未知来源'
        except ValueError:
            pass
        if not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in name.split('.')):
            return '未知来源'
        return name
    except (ValueError, UnicodeError):
        return '未知来源'


async def trends(db, days):
    today = utc_today()
    start, end = today - timedelta(days=days-1), today + timedelta(days=1)
    filters = (Event.created_at >= start, Event.created_at < end, Event.event_name == 'pageview')
    day = cast(func.timezone('UTC', Event.created_at), Date)
    rows = (await db.execute(select(day.label('day'), func.count(Event.id), func.count(func.distinct(Event.visitor_id)))
        .where(*filters).group_by(day).order_by(day))).all()
    daily = {stamp.isoformat(): {'day': stamp.isoformat(), 'pv': pv, 'uv': uv} for stamp, pv, uv in rows}
    pv, uv = (await db.execute(select(func.count(Event.id), func.count(func.distinct(Event.visitor_id))).where(*filters))).one()
    count = func.count(Event.id)
    popular = (await db.execute(select(Post.id, Post.title, count.label('pv'))
        .join(Event, Event.path == '/posts/' + cast(Post.id, String))
        .where(*filters, Post.status == 'published').group_by(Post.id)
        .order_by(count.desc(), Post.id).limit(10))).all()
    sources = defaultdict(int)
    stream = await db.stream(select(Event.referrer, func.count(Event.id)).where(*filters).group_by(Event.referrer))
    async for raw, amount in stream:
        name = source_domain(raw)
        if name not in sources and len(sources) >= 10000:
            name = '其他来源'
        sources[name] += amount
    ordered = sorted(sources.items(), key=lambda item: (-item[1], item[0]))
    referrers = [{'source': name, 'pv': amount} for name, amount in ordered[:10]]
    if len(ordered) > 10:
        referrers.append({'source': '其余来源', 'pv': sum(amount for _, amount in ordered[10:])})
    return {'timezone': 'UTC', 'days': days, 'start_date': start.date().isoformat(), 'end_date': today.date().isoformat(),
        'summary': {'pv': pv, 'uv': uv},
        'daily': [daily.get((start+timedelta(days=i)).date().isoformat(),
            {'day': (start+timedelta(days=i)).date().isoformat(), 'pv': 0, 'uv': 0}) for i in range(days)],
        'top_posts': [dict(row._mapping) for row in popular], 'referrers': referrers}
