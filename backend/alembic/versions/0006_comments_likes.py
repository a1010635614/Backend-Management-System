"""Two-level moderated comments and independent, seeded like counts."""
from alembic import op
import sqlalchemy as sa

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('posts', sa.Column('likes_count', sa.Integer(), nullable=False, server_default='0'))
    op.execute('UPDATE posts SET likes_count = GREATEST(COALESCE(likes, 0), 0)')
    op.create_check_constraint('ck_posts_likes_count_nonnegative', 'posts', 'likes_count >= 0')
    op.create_table('comments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('post_id', sa.Integer(), nullable=False),
        sa.Column('root_id', sa.Integer(), nullable=True),
        sa.Column('parent_id', sa.Integer(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('author_nickname', sa.String(40), nullable=False),
        sa.Column('author_email', sa.String(255), nullable=True),
        sa.Column('content', sa.String(2000), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('ip_hash', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id', name='pk_comments'),
        sa.ForeignKeyConstraint(['post_id'], ['posts.id'], name='fk_comments_post_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['root_id'], ['comments.id'], name='fk_comments_root_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['parent_id'], ['comments.id'], name='fk_comments_parent_id', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_comments_user_id', ondelete='SET NULL'),
        sa.CheckConstraint("status IN ('pending','approved','rejected')", name='ck_comments_status'),
        sa.CheckConstraint('char_length(author_nickname) BETWEEN 1 AND 40', name='ck_comments_nickname_length'),
        sa.CheckConstraint('char_length(content) BETWEEN 1 AND 2000', name='ck_comments_content_length'),
        sa.CheckConstraint('root_id IS NOT NULL OR parent_id IS NULL', name='ck_comments_root_parent'),
        sa.CheckConstraint('(root_id IS NULL OR root_id <> id) AND (parent_id IS NULL OR parent_id <> id)', name='ck_comments_no_self_refs'),
        sa.CheckConstraint("ip_hash ~ '^[a-f0-9]{64}$'", name='ck_comments_ip_hash'))
    for name, columns in (
        ('ix_comments_post_status_root_created_id', ['post_id','status','root_id','created_at','id']),
        ('ix_comments_status_created_id', ['status','created_at','id']),
        ('ix_comments_post_created_id', ['post_id','created_at','id']),
        ('ix_comments_root_id', ['root_id']), ('ix_comments_parent_id', ['parent_id']), ('ix_comments_user_id', ['user_id'])):
        op.create_index(name, 'comments', columns)


def downgrade():
    op.drop_table('comments')
    op.drop_constraint('ck_posts_likes_count_nonnegative', 'posts', type_='check')
    op.drop_column('posts', 'likes_count')
