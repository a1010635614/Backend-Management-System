"""Independent categories, covers, calculated reading time and singleton settings."""
import re

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def reading_minutes(content):
    # Frozen migration algorithm: never import mutable application services.
    text = re.sub(r'\[\[asset:[a-f0-9-]{36}\]\]', ' ', content)
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', text)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+|<[^>]*>|^\s*`{3,}[^\n]*|^\s*~{3,}[^\n]*', ' ', text, flags=re.MULTILINE)
    units = len(re.findall(r'[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+', text, flags=re.UNICODE))
    return max(1, (units + 499) // 500)


def upgrade():
    bind = op.get_bind()
    names = [row[0] for row in bind.execute(sa.text('SELECT DISTINCT category FROM posts'))]
    normalized = sorted({name.strip() for name in names if name and name.strip()})
    if any(len(name) > 40 for name in normalized):
        raise ValueError('0005 preflight: historical category exceeds 40 characters; resolve explicitly before migration')
    op.create_table('categories',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(40), nullable=False),
        sa.Column('slug', sa.String(60), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('name', name='uq_categories_name'), sa.UniqueConstraint('slug', name='uq_categories_slug'),
        sa.CheckConstraint('char_length(name) BETWEEN 1 AND 40', name='ck_categories_name_length'),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name='ck_categories_slug_format'))
    op.add_column('posts', sa.Column('category_id', sa.Integer(), nullable=True))
    op.add_column('posts', sa.Column('cover_asset_id', sa.String(36), nullable=True))
    op.add_column('posts', sa.Column('reading_time_minutes', sa.Integer(), nullable=False, server_default='1'))
    op.create_foreign_key('fk_posts_category_id', 'posts', 'categories', ['category_id'], ['id'], ondelete='RESTRICT')
    op.create_foreign_key('fk_posts_cover_asset_id', 'posts', 'assets', ['cover_asset_id'], ['id'], ondelete='SET NULL')
    op.create_index('ix_posts_category_id', 'posts', ['category_id'])
    op.create_index('ix_posts_cover_asset_id', 'posts', ['cover_asset_id'])
    op.create_check_constraint('ck_posts_reading_time_positive', 'posts', 'reading_time_minutes >= 1')
    table = sa.table('categories', sa.column('id', sa.Integer()), sa.column('name', sa.String()), sa.column('slug', sa.String()))
    if normalized:
        op.bulk_insert(table, [{'id': index, 'name': name, 'slug': f'category-{index}'} for index, name in enumerate(normalized, 1)])
        bind.execute(sa.text("SELECT setval(pg_get_serial_sequence('categories','id'), :value, true)"), {'value': len(normalized)})
    mapping = {name: index for index, name in enumerate(normalized, 1)}
    for raw in names:
        if raw and raw.strip():
            bind.execute(sa.text('UPDATE posts SET category_id=:identifier WHERE category=:raw'),
                         {'identifier': mapping[raw.strip()], 'raw': raw})
    for identifier, content in bind.execute(sa.text('SELECT id,content FROM posts')).all():
        bind.execute(sa.text('UPDATE posts SET reading_time_minutes=:minutes WHERE id=:identifier'),
                     {'identifier': identifier, 'minutes': reading_minutes(content)})
    op.create_table('site_settings',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=False, server_default='1'),
        sa.Column('site_title', sa.String(120), nullable=True), sa.Column('site_subtitle', sa.String(300), nullable=True),
        sa.Column('announcement', sa.String(1000), nullable=True), sa.Column('icp_number', sa.String(100), nullable=True),
        sa.Column('footer_links', postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('about_markdown', sa.Text(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('id = 1', name='ck_site_settings_singleton'),
        sa.CheckConstraint("jsonb_typeof(footer_links) = 'array'", name='ck_site_settings_footer_array'))
    op.execute("INSERT INTO site_settings(id,site_title,site_subtitle) VALUES(1,'纸间','记录生活与思考')")


def downgrade():
    op.execute('UPDATE posts p SET category=c.name FROM categories c WHERE p.category_id=c.id')
    op.execute('UPDATE posts SET read_minutes=reading_time_minutes')
    op.drop_table('site_settings')
    op.drop_constraint('ck_posts_reading_time_positive', 'posts', type_='check')
    op.drop_index('ix_posts_cover_asset_id', table_name='posts')
    op.drop_index('ix_posts_category_id', table_name='posts')
    op.drop_constraint('fk_posts_cover_asset_id', 'posts', type_='foreignkey')
    op.drop_constraint('fk_posts_category_id', 'posts', type_='foreignkey')
    for column in ('reading_time_minutes', 'cover_asset_id', 'category_id'):
        op.drop_column('posts', column)
    op.drop_table('categories')
