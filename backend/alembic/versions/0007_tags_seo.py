"""Independent tags, article associations and publication pinning."""
from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('tags',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(24), nullable=False),
        sa.Column('slug', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_tags'),
        sa.UniqueConstraint('name', name='uq_tags_name'),
        sa.UniqueConstraint('slug', name='uq_tags_slug'),
        sa.CheckConstraint('char_length(name) BETWEEN 1 AND 24', name='ck_tags_name_length'),
        sa.CheckConstraint("char_length(slug) BETWEEN 1 AND 64 AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name='ck_tags_slug_format'))
    op.create_table('post_tags',
        sa.Column('post_id', sa.Integer(), nullable=False),
        sa.Column('tag_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('post_id', 'tag_id', name='pk_post_tags'),
        sa.ForeignKeyConstraint(['post_id'], ['posts.id'], name='fk_post_tags_post_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tag_id'], ['tags.id'], name='fk_post_tags_tag_id', ondelete='CASCADE'))
    op.create_index('ix_post_tags_tag_id', 'post_tags', ['tag_id'])
    op.add_column('posts', sa.Column('is_pinned', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_index('ix_posts_status_pinned_created_id', 'posts', ['status', 'is_pinned', 'created_at', 'id'])


def downgrade():
    op.drop_index('ix_posts_status_pinned_created_id', table_name='posts')
    op.drop_table('post_tags')
    op.drop_table('tags')
    op.drop_column('posts', 'is_pinned')
