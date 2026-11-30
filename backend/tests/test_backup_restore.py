import asyncio
import os
from pathlib import Path
import re
import subprocess
import sys

import asyncpg
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'deploy/scripts'))
from database_tools import DatabaseError, PostgresClient


async def test_custom_backup_restores_exact_rows_and_rejects_overwrite(isolated, tmp_path):
    source_url, target_url = os.environ.get('BACKUP_DATABASE_URL', ''), os.environ.get('RESTORE_DATABASE_URL', '')
    match = re.fullmatch(r'postgresql\+asyncpg://blog_test@127\.0\.0\.1:([0-9]+)/backupsource', source_url)
    assert match and target_url == source_url.replace('/backupsource', '/backuprestore')
    port = int(match[1])
    assert port > 1024 and port != 5432
    env = {**os.environ, 'DATABASE_URL': source_url}
    result = await asyncio.to_thread(subprocess.run,
        [sys.executable, '-m', 'alembic', 'upgrade', 'head'],
        cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, timeout=30)
    assert result.returncode == 0, (result.stdout + result.stderr).decode(errors='replace')
    connection = await asyncpg.connect(source_url.replace('postgresql+asyncpg://', 'postgresql://'), timeout=5)
    try:
        user = await connection.fetchval("INSERT INTO users(email,role) VALUES('restore@example.com','editor') RETURNING id")
        await connection.execute("INSERT INTO posts(title,summary,content,category,read_minutes,views,likes,author_id) "
            "VALUES($1,$2,$3,'技术',2,17,3,$4)", '恢复核验', '正文与附件保持不变', '# 中文标题\n\n包含单引号 \' 和 Markdown。', user)
        await connection.execute("INSERT INTO assets(id,key,filename,content_type,size,owner_id,state) "
            "VALUES('f7b273ca-25f4-47bf-b1b7-010781746c61','uploads/restore.png','恢复.png','image/png',12,$1,'ready')", user)
        await connection.execute("INSERT INTO analytics_events(event_name,path,visitor_id) VALUES('pageview','/posts/1','restore-fixture')")
        category_id = await connection.fetchval("INSERT INTO categories(name,slug,sort_order) VALUES('恢复分类','restore-category',7) RETURNING id")
        await connection.execute("UPDATE posts SET category_id=$1,cover_asset_id='f7b273ca-25f4-47bf-b1b7-010781746c61',reading_time_minutes=3 WHERE author_id=$2",category_id,user)
        await connection.execute("UPDATE site_settings SET site_title='恢复后的标题',footer_links='[{\"name\":\"示例\",\"url\":\"https://example.com\"}]'::jsonb WHERE id=1")
        await connection.execute("INSERT INTO assets(id,key,filename,content_type,size,owner_id,state) VALUES('47c48604-591b-4ac4-bcff-442ea52b76ad','uploads/deleting.png','待清理.png','image/png',12,$1,'deleting')",user)
    finally:
        await connection.close()
    connection=await asyncpg.connect(source_url.replace('postgresql+asyncpg://','postgresql://'))
    try:
        post_id=await connection.fetchval('SELECT id FROM posts WHERE author_id=$1',user)
        await connection.execute("INSERT INTO comments(post_id,user_id,author_nickname,author_email,content,ip_hash,status) VALUES($1,$2,'恢复评论','private@example.com','保留回复内容',$3,'approved')",post_id,user,'a'*64)
        await connection.execute('UPDATE posts SET likes_count=9,is_pinned=true WHERE id=$1',post_id)
        for name,slug in (('恢复标签二','tag-2'),('恢复标签一','tag-1')):
            tag_id=await connection.fetchval('INSERT INTO tags(name,slug) VALUES($1,$2) RETURNING id',name,slug)
            await connection.execute('INSERT INTO post_tags(post_id,tag_id) VALUES($1,$2)',post_id,tag_id)
    finally: await connection.close()
    settings = {'bin_dir': os.environ['POSTGRES_BIN'], 'host': '127.0.0.1', 'port': port}
    source = PostgresClient([], 'blog_test', 'backupsource', **settings)
    target = PostgresClient([], 'blog_test', 'backuprestore', **settings)
    expected = await asyncio.to_thread(source.fingerprint)
    archive = tmp_path / 'fixture.dump'
    metadata = await asyncio.to_thread(source.dump, archive, source_commit='a' * 40)
    restored = await asyncio.to_thread(target.restore_empty, archive, metadata)
    assert restored == expected
    assert restored['users']['count'] == restored['posts']['count'] == 1 and restored['assets']['count']==2
    assert await asyncio.to_thread(target.query,"SELECT state FROM assets WHERE id='47c48604-591b-4ac4-bcff-442ea52b76ad';")=='deleting'
    assert restored['categories']['count'] == restored['site_settings']['count'] == 1
    assert restored['comments']['count']==1 and metadata['schema']=='0007'
    assert restored['tags']['count']==restored['post_tags']['count']==2
    with pytest.raises(DatabaseError, match='not empty'):
        await asyncio.to_thread(target.restore_empty, archive, metadata)
    assert await asyncio.to_thread(target.fingerprint) == expected
    corrupt = tmp_path / 'corrupt'; corrupt.mkdir()
    changed = corrupt / archive.name
    changed.write_bytes(archive.read_bytes() + b'changed')
    with pytest.raises(DatabaseError, match='digest'):
        await asyncio.to_thread(target.restore_empty, changed, metadata)


@pytest.mark.parametrize('revision',['0003','0004','0005','0006'])
async def test_legacy_backup_restore_does_not_require_0005_tables(isolated,tmp_path,revision):
    url=os.environ['TEST_DATABASE_URL']
    match=re.fullmatch(r'postgresql\+asyncpg://blog_test@127\.0\.0\.1:([0-9]+)/blogtest',url)
    assert match and int(match[1])>1024 and int(match[1])!=5432
    settings={'bin_dir':os.environ['POSTGRES_BIN'],'host':'127.0.0.1','port':int(match[1])}
    controller=PostgresClient([],'blog_test','blogtest',**settings)
    source_name='compat_source_'+revision;target_name='compat_restore_'+revision
    for name in (source_name,target_name):await asyncio.to_thread(controller.query,'CREATE DATABASE '+name+';')
    env={**os.environ,'DATABASE_URL':url.removesuffix('/blogtest')+'/'+source_name}
    result=await asyncio.to_thread(subprocess.run,[sys.executable,'-m','alembic','upgrade',revision],
        cwd=Path(__file__).resolve().parents[1],env=env,capture_output=True,timeout=30)
    assert result.returncode==0,(result.stdout+result.stderr).decode(errors='replace')
    source=PostgresClient([],'blog_test',source_name,**settings);target=PostgresClient([],'blog_test',target_name,**settings)
    await asyncio.to_thread(source.query,"INSERT INTO users(email,role) VALUES('legacy-restore@example.com','editor');")
    if revision=='0006':
        await asyncio.to_thread(source.query,"INSERT INTO posts(title,summary,content,category,read_minutes,views,likes,likes_count) VALUES('历史六','摘要','正文','技术',1,3,4,9); INSERT INTO comments(post_id,author_nickname,content,ip_hash,status) SELECT id,'历史评论','正文',repeat('a',64),'approved' FROM posts;")
    archive=tmp_path/('schema-'+revision+'.dump');expected=await asyncio.to_thread(source.fingerprint)
    metadata=await asyncio.to_thread(source.dump,archive,source_commit='b'*40)
    assert metadata['schema']==revision
    restored=await asyncio.to_thread(target.restore_empty,archive,metadata)
    assert restored==expected and restored['users']['count']==1
    assert ('categories' in restored)==(revision in ('0005','0006')) and ('site_settings' in restored)==(revision in ('0005','0006'))
    assert ('comments' in restored)==(revision=='0006')
    if revision=='0006':assert restored['comments']['count']==restored['posts']['count']==1
    assert 'tags' not in restored and 'post_tags' not in restored
