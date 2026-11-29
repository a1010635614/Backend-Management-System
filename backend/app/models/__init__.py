from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func, text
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
                      CheckConstraint('reading_time_minutes >= 1', name='ck_posts_reading_time_positive'))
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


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
