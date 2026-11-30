import asyncio
import os
from pathlib import Path
import re
import subprocess
import sys

import asyncpg
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'deploy/scripts'))
from database_tools import PostgresClient


async def test_upgrade_preserves_legacy_articles_users_and_attachments(isolated):
    url = os.getenv('UPGRADE_DATABASE_URL')
    assert url and re.fullmatch(r'postgresql\+asyncpg://blog_test@127\.0\.0\.1:[0-9]+/upgradecheck', url)
    env = {**os.environ, 'DATABASE_URL': url}

    async def migrate(*args):
        stage = ' '.join(args)
        print('Legacy migration check: ' + stage, flush=True)
        # The CLI is synchronous in production too. Keep its wait/kill handling
        # independent of the test runner's session-scoped asyncio child watcher.
        def run():
            return subprocess.run([sys.executable, '-m', 'alembic', *args],
                cwd=Path(__file__).resolve().parents[1], env=env,
                capture_output=True, timeout=25)
        try:
            result = await asyncio.wait_for(asyncio.to_thread(run), timeout=35)
        except subprocess.TimeoutExpired as error:
            pytest.fail('Alembic subprocess timed out at '+stage+'\n'+
                        ((error.stdout or b'')+(error.stderr or b'')).decode(errors='replace'))
        assert result.returncode == 0, (result.stdout + result.stderr).decode(errors='replace')
        print('Legacy migration completed: ' + stage, flush=True)

    await migrate('upgrade', '0002')
    dsn = url.replace('postgresql+asyncpg://', 'postgresql://', 1)
    connection = await asyncpg.connect(dsn)
    try:
        user = await connection.fetchval("INSERT INTO users(email) VALUES('legacy@example.com') RETURNING id")
        post = await connection.fetchval("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes) VALUES('旧文章','旧摘要','原始正文','技术',1,9,2) RETURNING id")
        await connection.execute("INSERT INTO assets(id,key,filename,content_type,size,owner_id,state) VALUES('f7b273ca-25f4-47bf-b1b7-010781746c61','uploads/legacy.png','旧图片.png','image/png',12,$1,'ready')", user)
    finally:
        await connection.close()
    client = PostgresClient([], 'blog_test', 'upgradecheck', bin_dir=os.environ['POSTGRES_BIN'],
                            host='127.0.0.1', port=int(dsn.split(':')[-1].split('/')[0]))
    legacy = await asyncio.to_thread(client.fingerprint, legacy_data=True)
    await migrate('upgrade', 'head')

    await migrate('check')
    assert await asyncio.to_thread(client.fingerprint, legacy_data=True) == legacy
    connection = await asyncpg.connect(dsn)
    try:
        row = await connection.fetchrow('SELECT * FROM posts WHERE id=$1', post)
        assert row['content'] == '原始正文' and row['views'] == 9 and row['status'] == 'published'
        assert row['updated_at'] == row['created_at']
        assert await connection.fetchval('SELECT role FROM users WHERE id=$1', user) == 'viewer'
        assert await connection.fetchval('SELECT count(*) FROM assets') == 1
    finally:
        await connection.close()
    await migrate('downgrade', '0002')
    connection = await asyncpg.connect(dsn)
    try:
        assert await connection.fetchval('SELECT content FROM posts WHERE id=$1', post) == '原始正文'
        assert await connection.fetchval('SELECT count(*) FROM assets') == 1
    finally:
        await connection.close()
    await migrate('upgrade', 'head')


async def test_0004_upgrade_downgrade_preserves_0003_data(isolated):
    url = os.environ['UPGRADE_DATABASE_URL']
    assert re.fullmatch(r'postgresql\+asyncpg://blog_test@127\.0\.0\.1:[0-9]+/upgradecheck', url)
    env = {**os.environ, 'DATABASE_URL': url}
    async def migrate(*args):
        result = await asyncio.to_thread(subprocess.run, [sys.executable, '-m', 'alembic', *args],
            cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, timeout=30)
        assert result.returncode == 0, (result.stdout + result.stderr).decode(errors='replace')
    await migrate('upgrade', 'head')
    await migrate('downgrade', '0003')
    connection = await asyncpg.connect(url.replace('postgresql+asyncpg://', 'postgresql://', 1))
    try:
        identifier = await connection.fetchval("INSERT INTO users(email,role) VALUES('profile-migration@example.com','editor') RETURNING id")
    finally:
        await connection.close()
    await migrate('upgrade', '0004')
    # Model drift is checked after returning to the current head, not historical 0004.
    connection = await asyncpg.connect(url.replace('postgresql+asyncpg://', 'postgresql://', 1))
    try:
        row = await connection.fetchrow('SELECT * FROM users WHERE id=$1', identifier)
        assert row['email'] == 'profile-migration@example.com' and row['role'] == 'editor'
        assert row['nickname'] is row['avatar_asset_id'] is row['bio'] is None
        await connection.execute("UPDATE users SET nickname='迁移测试',bio='简介' WHERE id=$1", identifier)
    finally:
        await connection.close()
    await migrate('downgrade', '0003')
    connection = await asyncpg.connect(url.replace('postgresql+asyncpg://', 'postgresql://', 1))
    try:
        row = await connection.fetchrow('SELECT * FROM users WHERE id=$1', identifier)
        assert row['email'] == 'profile-migration@example.com' and 'nickname' not in row
    finally:
        await connection.close()
    await migrate('upgrade', 'head')
    await migrate('check')


async def migrate_admin_core(*args, success=True):
    url=os.environ['UPGRADE_DATABASE_URL']
    assert re.fullmatch(r'postgresql\+asyncpg://blog_test@127\.0\.0\.1:[0-9]+/upgradecheck',url)
    result=await asyncio.to_thread(subprocess.run,[sys.executable,'-m','alembic',*args],
        cwd=Path(__file__).resolve().parents[1],env={**os.environ,'DATABASE_URL':url},capture_output=True,timeout=30)
    assert (result.returncode==0)==success,(result.stdout+result.stderr).decode(errors='replace')
    print('Admin core migration '+ ' '.join(args)+': '+('passed' if success else 'rejected as expected'),flush=True)


async def test_0005_category_backfill_roundtrip_and_downgrade_snapshots(isolated):
    await migrate_admin_core('upgrade','head');await migrate_admin_core('downgrade','0004')
    dsn=os.environ['UPGRADE_DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://',1)
    connection=await asyncpg.connect(dsn)
    identifiers=[]
    try:
        for name in (' 中文分类 ','中文分类',' \t'):
            identifiers.append(await connection.fetchval("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes) VALUES('迁移','摘要',$1,$2,9,4,2) RETURNING id",'中'*501,name))
    finally: await connection.close()
    await migrate_admin_core('upgrade','0005')
    connection=await asyncpg.connect(dsn)
    try:
        rows=await connection.fetch('SELECT * FROM posts WHERE id=ANY($1::int[]) ORDER BY id',identifiers)
        assert rows[0]['category_id']==rows[1]['category_id'] and rows[0]['category_id'] is not None and rows[2]['category_id'] is None
        assert all(row['reading_time_minutes']==2 and row['read_minutes']==9 and row['views']==4 for row in rows)
        category_id=rows[0]['category_id']
        assert await connection.fetchval('SELECT slug FROM categories WHERE id=$1',category_id)==f'category-{category_id}'
        await connection.execute("UPDATE categories SET name='回退名称' WHERE id=$1",category_id)
        assert await connection.fetchval('SELECT count(*) FROM site_settings')==1
    finally: await connection.close()
    await migrate_admin_core('downgrade','0004')
    connection=await asyncpg.connect(dsn)
    try:
        row=await connection.fetchrow('SELECT * FROM posts WHERE id=$1',identifiers[0])
        assert row['category']=='回退名称' and row['read_minutes']==2 and row['content']=='中'*501
        assert 'category_id' not in row and 'cover_asset_id' not in row
    finally: await connection.close()
    await migrate_admin_core('upgrade','0005')


async def test_0005_oversized_historical_category_rolls_back_atomically(isolated):
    await migrate_admin_core('upgrade','head');await migrate_admin_core('downgrade','0004')
    dsn=os.environ['UPGRADE_DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://',1)
    connection=await asyncpg.connect(dsn)
    try:
        identifier=await connection.fetchval("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes) VALUES('超长','摘要','正文',$1,1,0,0) RETURNING id",'类'*41)
    finally: await connection.close()
    await migrate_admin_core('upgrade','0005',success=False)
    connection=await asyncpg.connect(dsn)
    try:
        assert await connection.fetchval('SELECT version_num FROM alembic_version')=='0004'
        assert await connection.fetchval("SELECT to_regclass('public.categories')") is None
        assert await connection.fetchval('SELECT category FROM posts WHERE id=$1',identifier)=='类'*41
        await connection.execute("UPDATE posts SET category='已修正' WHERE id=$1",identifier)
    finally: await connection.close()
    await migrate_admin_core('upgrade','0005')


async def test_current_head_has_no_model_drift(isolated):
    await migrate_admin_core('upgrade','head');await migrate_admin_core('check')


async def test_0007_tags_pinning_roundtrip_and_cascades(isolated):
    await migrate_admin_core('upgrade','head');await migrate_admin_core('downgrade','0006')
    dsn=os.environ['UPGRADE_DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://',1)
    connection=await asyncpg.connect(dsn)
    try:
        identifier=await connection.fetchval("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes,likes_count) VALUES('标签迁移','摘要','正文','技术',1,8,13,15) RETURNING id")
        comment=await connection.fetchval("INSERT INTO comments(post_id,author_nickname,content,ip_hash) VALUES($1,'访客','不变',$2) RETURNING id",identifier,'b'*64)
        original=await connection.fetchval('SELECT to_jsonb(p)::text FROM posts p WHERE id=$1',identifier)
    finally:await connection.close()
    await migrate_admin_core('upgrade','0007');await migrate_admin_core('check')
    connection=await asyncpg.connect(dsn)
    try:
        assert await connection.fetchval('SELECT is_pinned FROM posts WHERE id=$1',identifier) is False
        assert await connection.fetchval('SELECT count(*) FROM tags')==0
        tag=await connection.fetchval("INSERT INTO tags(name,slug) VALUES('中文','tag-1') RETURNING id")
        await connection.execute('INSERT INTO post_tags VALUES($1,$2)',identifier,tag)
        with pytest.raises(asyncpg.UniqueViolationError):
            async with connection.transaction():await connection.execute('INSERT INTO post_tags VALUES($1,$2)',identifier,tag)
        await connection.execute('DELETE FROM tags WHERE id=$1',tag)
        assert await connection.fetchval('SELECT count(*) FROM post_tags')==0
        tag=await connection.fetchval("INSERT INTO tags(name,slug) VALUES('保留','tag-2') RETURNING id")
        extra=await connection.fetchval("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes) VALUES('删除测试','摘要','正文','技术',1,0,0) RETURNING id")
        await connection.execute('INSERT INTO post_tags VALUES($1,$2)',extra,tag)
        await connection.execute('DELETE FROM posts WHERE id=$1',extra)
        assert await connection.fetchval('SELECT count(*) FROM post_tags')==0
        await connection.execute('UPDATE posts SET is_pinned=true WHERE id=$1',identifier)
    finally:await connection.close()
    await migrate_admin_core('downgrade','0006')
    connection=await asyncpg.connect(dsn)
    try:
        assert await connection.fetchval("SELECT to_regclass('public.tags')") is None
        assert await connection.fetchval('SELECT to_jsonb(p)::text FROM posts p WHERE id=$1',identifier)==original
        assert await connection.fetchval('SELECT content FROM comments WHERE id=$1',comment)=='不变'
    finally:await connection.close()
    await migrate_admin_core('upgrade','0007');await migrate_admin_core('check')


async def test_0006_likes_seed_comments_and_roundtrip(isolated):
    await migrate_admin_core('upgrade','head');await migrate_admin_core('downgrade','0005')
    dsn=os.environ['UPGRADE_DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://',1)
    connection=await asyncpg.connect(dsn)
    ids=[]
    try:
        for likes in (8,-3,0):
            ids.append(await connection.fetchval("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes) VALUES('点赞迁移','摘要','正文','技术',1,2,$1) RETURNING id",likes))
    finally: await connection.close()
    await migrate_admin_core('upgrade','0006')
    connection=await asyncpg.connect(dsn)
    try:
        rows=await connection.fetch('SELECT likes,likes_count FROM posts WHERE id=ANY($1::int[]) ORDER BY id',ids)
        assert [(r['likes'],r['likes_count']) for r in rows]==[(8,8),(-3,0),(0,0)]
        comment=await connection.fetchval("INSERT INTO comments(post_id,author_nickname,content,ip_hash) VALUES($1,'访客','正文',$2) RETURNING id",ids[0],'a'*64)
        await connection.execute('UPDATE posts SET likes_count=likes_count+1 WHERE id=$1',ids[0])
        assert await connection.fetchval('SELECT likes FROM posts WHERE id=$1',ids[0])==8
        assert await connection.fetchval('SELECT status FROM comments WHERE id=$1',comment)=='pending'
    finally: await connection.close()
    await migrate_admin_core('downgrade','0005')
    connection=await asyncpg.connect(dsn)
    try:
        assert await connection.fetchval("SELECT to_regclass('public.comments')") is None
        assert await connection.fetchval('SELECT likes FROM posts WHERE id=$1',ids[0])==8
    finally: await connection.close()
    await migrate_admin_core('upgrade','0006')
    await migrate_admin_core('upgrade','head');await migrate_admin_core('check')
