"""Add nullable profiles without changing existing users, posts or attachments."""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('nickname', sa.String(64), nullable=True))
    op.add_column('users', sa.Column('avatar_asset_id', sa.String(36), nullable=True))
    op.add_column('users', sa.Column('bio', sa.String(300), nullable=True))
    op.create_foreign_key('fk_users_avatar_asset_id', 'users', 'assets', ['avatar_asset_id'], ['id'],
                          ondelete='SET NULL')
    op.create_index('ix_users_avatar_asset_id', 'users', ['avatar_asset_id'])


def downgrade():
    op.drop_index('ix_users_avatar_asset_id', table_name='users')
    op.drop_constraint('fk_users_avatar_asset_id', 'users', type_='foreignkey')
    op.drop_column('users', 'bio')
    op.drop_column('users', 'avatar_asset_id')
    op.drop_column('users', 'nickname')
