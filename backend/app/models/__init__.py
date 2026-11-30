from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, PrimaryKeyConstraint, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class User(Base):
    __tablename__ = 'users'
    __table_args__ = (CheckConstraint("role IN ('admin','editor','viewer')", name='ck_users_role'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(20), default='viewer', server_default='viewer')
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default='true')
    nickname: Mapped[str | None] = mapped_column(String(64), nullable=True)
    avatar_asset_id: Mapped[str | None] = mapped_column(String(36), ForeignKey(
        'assets.id', name='fk_users_avatar_asset_id', ondelete='SET NULL', use_alter=True), nullable=True, index=True)
    bio: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Post(Base):
    __tablename__ = 'posts'
    __table_args__ = (CheckConstraint("status IN ('draft','published')", name='ck_posts_status'),
                      CheckConstraint('reading_time_minutes >= 1', name='ck_posts_reading_time_positive'),
                      CheckConstraint('likes_count >= 0', name='ck_posts_likes_count_nonnegative'),
                      Index('ix_posts_status_pinned_created_id', 'status', 'is_pinned', 'created_at', 'id'))
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    summary: Mapped[str] = mapped_column(String(500))
    content: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60), default='生活随笔')
    category_id: Mapped[int | None] = mapped_column(ForeignKey('categories.id', name='fk_posts_category_id', ondelete='RESTRICT'), nullable=True, index=True)
    cover_asset_id: Mapped[str | None] = mapped_column(String(36), ForeignKey('assets.id', name='fk_posts_cover_asset_id', ondelete='SET NULL', use_alter=True), nullable=True, index=True)
    reading_time_minutes: Mapped[int] = mapped_column(Integer, default=1, server_default='1')
    status: Mapped[str] = mapped_column(String(20), default='draft', server_default='published', index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    read_minutes: Mapped[int] = mapped_column(Integer, default=1)
    views: Mapped[int] = mapped_column(BigInteger, default=0)
    likes: Mapped[int] = mapped_column(BigInteger, default=0)
    likes_count: Mapped[int] = mapped_column(Integer, default=0, server_default='0')
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text('false'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Tag(Base):
    __tablename__ = 'tags'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='pk_tags'),
        UniqueConstraint('name', name='uq_tags_name'),
        UniqueConstraint('slug', name='uq_tags_slug'),
        CheckConstraint('char_length(name) BETWEEN 1 AND 24', name='ck_tags_name_length'),
        CheckConstraint("char_length(slug) BETWEEN 1 AND 64 AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name='ck_tags_slug_format'),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(24))
    slug: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PostTag(Base):
    __tablename__ = 'post_tags'
    __table_args__ = (PrimaryKeyConstraint('post_id', 'tag_id', name='pk_post_tags'),
                      Index('ix_post_tags_tag_id', 'tag_id'))
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id', name='fk_post_tags_post_id', ondelete='CASCADE'), primary_key=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey('tags.id', name='fk_post_tags_tag_id', ondelete='CASCADE'), primary_key=True)


class Comment(Base):
    __tablename__ = 'comments'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='pk_comments'),
        CheckConstraint("status IN ('pending','approved','rejected')", name='ck_comments_status'),
        CheckConstraint('char_length(author_nickname) BETWEEN 1 AND 40', name='ck_comments_nickname_length'),
        CheckConstraint('char_length(content) BETWEEN 1 AND 2000', name='ck_comments_content_length'),
        CheckConstraint('root_id IS NOT NULL OR parent_id IS NULL', name='ck_comments_root_parent'),
        CheckConstraint('(root_id IS NULL OR root_id <> id) AND (parent_id IS NULL OR parent_id <> id)', name='ck_comments_no_self_refs'),
        CheckConstraint("ip_hash ~ '^[a-f0-9]{64}$'", name='ck_comments_ip_hash'),
        Index('ix_comments_post_status_root_created_id','post_id','status','root_id','created_at','id'),
        Index('ix_comments_status_created_id','status','created_at','id'),
        Index('ix_comments_post_created_id','post_id','created_at','id'),
        Index('ix_comments_root_id','root_id'), Index('ix_comments_parent_id','parent_id'), Index('ix_comments_user_id','user_id'),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id',name='fk_comments_post_id',ondelete='CASCADE'))
    root_id: Mapped[int | None] = mapped_column(ForeignKey('comments.id',name='fk_comments_root_id',ondelete='CASCADE'),nullable=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey('comments.id',name='fk_comments_parent_id',ondelete='SET NULL'),nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id',name='fk_comments_user_id',ondelete='SET NULL'),nullable=True)
    author_nickname: Mapped[str] = mapped_column(String(40))
    author_email: Mapped[str | None] = mapped_column(String(255),nullable=True)
    content: Mapped[str] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(20),default='pending',server_default='pending')
    ip_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(),onupdate=func.now())


class Asset(Base):
    __tablename__ = 'assets'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    key: Mapped[str] = mapped_column(String(500), unique=True)
    filename: Mapped[str] = mapped_column(String(180))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(BigInteger)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    state: Mapped[str] = mapped_column(String(20), default='pending')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Category(Base):
    __tablename__ = 'categories'
    __table_args__ = (
        UniqueConstraint('name', name='uq_categories_name'),
        UniqueConstraint('slug', name='uq_categories_slug'),
        CheckConstraint('char_length(name) BETWEEN 1 AND 40', name='ck_categories_name_length'),
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name='ck_categories_slug_format'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    slug: Mapped[str] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default='0')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SiteSettings(Base):
    __tablename__ = 'site_settings'
    __table_args__ = (
        CheckConstraint('id = 1', name='ck_site_settings_singleton'),
        CheckConstraint("jsonb_typeof(footer_links) = 'array'", name='ck_site_settings_footer_array'),
    )
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False, default=1, server_default='1')
    site_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    site_subtitle: Mapped[str | None] = mapped_column(String(300), nullable=True)
    announcement: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    icp_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    footer_links: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    about_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Event(Base):
    __tablename__ = 'analytics_events'
    id: Mapped[int] = mapped_column(primary_key=True)
    event_name: Mapped[str] = mapped_column(String(80))
    path: Mapped[str] = mapped_column(String(500))
    visitor_id: Mapped[str | None] = mapped_column(String(100))
    referrer: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class LegacyEmailCode(Base):
    """Retained for reversible schema upgrades; new authentication uses Redis only."""
    __tablename__ = 'email_codes'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), index=True)
    digest: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
