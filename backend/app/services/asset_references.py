"""One marker grammar and publication-independent persisted reference counts."""
import re
from sqlalchemy import BigInteger, String, select, text

ASSET_PATTERN = re.compile(r'\[\[asset:([a-f0-9-]{36})\]\]')
SOURCES = ('post_content', 'post_cover', 'user_avatar', 'site_about')


def asset_ids(content):
    return set(ASSET_PATTERN.findall(content or ''))


def reference_counts():
    # A single scan per reference surface, not one whole-body scan per asset.
    return text('''
        SELECT asset_id,
          count(*) FILTER (WHERE source='post_content') AS post_content,
          count(*) FILTER (WHERE source='post_cover') AS post_cover,
          count(*) FILTER (WHERE source='user_avatar') AS user_avatar,
          count(*) FILTER (WHERE source='site_about') AS site_about
        FROM (
          SELECT m[1] AS asset_id, 'post_content' AS source
            FROM posts p CROSS JOIN LATERAL regexp_matches(p.content,:asset_pattern,'g') m
          UNION ALL SELECT cover_asset_id,'post_cover' FROM posts WHERE cover_asset_id IS NOT NULL
          UNION ALL SELECT avatar_asset_id,'user_avatar' FROM users WHERE avatar_asset_id IS NOT NULL
          UNION ALL SELECT m[1],'site_about' FROM site_settings s
            CROSS JOIN LATERAL regexp_matches(s.about_markdown,:asset_pattern,'g') m
        ) refs GROUP BY asset_id
    ''').bindparams(asset_pattern=ASSET_PATTERN.pattern).columns(
        asset_id=String, **{name: BigInteger for name in SOURCES}).subquery('asset_refs')


async def count_references(identifier, db):
    refs = reference_counts()
    row = (await db.execute(select(refs).where(refs.c.asset_id == identifier))).mappings().first()
    counts = {name: int(row[name]) if row else 0 for name in SOURCES}
    return sum(counts.values()), counts
